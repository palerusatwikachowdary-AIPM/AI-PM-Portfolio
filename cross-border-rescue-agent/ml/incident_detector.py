"""
incident_detector.py
Real-time incident detection: scans the live payment feed for a
corridor where MULTIPLE independent merchants are failing at once,
and computes an evidence-backed Incident Score from several signals -
not a single hardcoded threshold. Every score comes with the exact
evidence behind it, so it's defensible if questioned.
"""

from collections import defaultdict
from datetime import datetime

def _parse_time(ts, now):
    t = datetime.strptime(ts, "%H:%M:%S").replace(year=now.year, month=now.month, day=now.day)
    return t

def detect_incidents(live_feed, baselines, min_merchants=3, window_minutes=10):
    now = datetime.now()

    recent_events = []
    for e in live_feed:
        try:
            t = _parse_time(e["timestamp"], now)
            delta_minutes = (now - t).total_seconds() / 60
            if -1 <= delta_minutes <= window_minutes:
                recent_events.append(e)
        except (ValueError, KeyError):
            continue

    corridor_failures = defaultdict(list)
    for e in recent_events:
        if e.get("status") == "failed":
            corridor_failures[e["corridor"]].append(e)

    incidents = []
    for corridor, events in corridor_failures.items():
        merchants = sorted(set(e["merchant_name"] for e in events))
        if len(merchants) < min_merchants:
            continue

        provider_counts = defaultdict(int)
        for e in events:
            provider_counts[e["provider"]] += 1
        top_provider, top_count = max(provider_counts.items(), key=lambda x: x[1])
        provider_concentration_pct = round((top_count / len(events)) * 100, 1)

        times = [_parse_time(e["timestamp"], now) for e in events]
        span_minutes = round((max(times) - min(times)).total_seconds() / 60, 1)

        baseline_rate = round(baselines.get(corridor, {}).get("failure_rate", 0) * 100, 1)
        total_recent_corridor = [e for e in recent_events if e["corridor"] == corridor]
        recent_rate = round((len(events) / len(total_recent_corridor)) * 100, 1) if total_recent_corridor else 0
        deviation_ratio = round(recent_rate / baseline_rate, 2) if baseline_rate > 0 else 0

        # Composite score from four independent signals, each capped so no
        # single factor can dominate the result.
        merchant_component = min(len(merchants) * 15, 40)
        provider_component = min(provider_concentration_pct * 0.25, 25)
        clustering_component = min(max(0, (10 - span_minutes)) * 2, 20)
        deviation_component = min(deviation_ratio * 10, 15) if deviation_ratio else 0
        score = min(round(merchant_component + provider_component + clustering_component + deviation_component), 99)

        incidents.append({
            "corridor": corridor,
            "incident_score": score,
            "affected_merchant_count": len(merchants),
            "affected_merchants": merchants,
            "window_minutes": window_minutes,
            "time_span_minutes": span_minutes,
            "top_provider": top_provider,
            "provider_concentration_pct": provider_concentration_pct,
            "recent_failure_rate_pct": recent_rate,
            "baseline_failure_rate_pct": baseline_rate,
            "deviation_ratio": deviation_ratio,
            "likely_cause": f"{top_provider} is involved in {provider_concentration_pct}% of these failures, across {len(merchants)} independent merchants within {span_minutes} minutes - consistent with a banking partner or network issue, not isolated merchant problems."
        })

    incidents.sort(key=lambda x: x["incident_score"], reverse=True)
    return {"incidents": incidents, "checked_at": now.strftime("%H:%M:%S")}
