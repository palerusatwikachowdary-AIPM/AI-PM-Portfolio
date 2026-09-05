"""
anomaly_engine.py
Compares a payment against its corridor's normal/baseline behavior
to detect if it is degrading. Also computes rolling corridor risk
trends, cross-merchant correlation, and now a daily time-series for
actual chart rendering (corridor risk over time, money flow over time).
"""

import pandas as pd
from datetime import datetime, timedelta

def compute_corridor_baselines(csv_path="data/synthetic_payments.csv"):
    df = pd.read_csv(csv_path)

    baselines = df.groupby("corridor")["processing_duration_minutes"].agg(
        median_minutes="median",
        p90_minutes=lambda x: x.quantile(0.9)
    ).reset_index()

    failure_rates = df.groupby("corridor")["status"].apply(
        lambda x: (x == "failed").mean()
    ).reset_index(name="failure_rate")

    baselines = baselines.merge(failure_rates, on="corridor")

    return baselines.set_index("corridor").to_dict(orient="index")


def compute_rolling_corridor_risk(csv_path="data/synthetic_payments.csv", recent_days=7, baseline_days=30):
    df = pd.read_csv(csv_path)
    df["timestamp"] = pd.to_datetime(df["timestamp"])

    most_recent_date = df["timestamp"].max()
    recent_cutoff = most_recent_date - timedelta(days=recent_days)
    baseline_cutoff = most_recent_date - timedelta(days=baseline_days)

    recent_df = df[df["timestamp"] >= recent_cutoff]
    baseline_df = df[df["timestamp"] >= baseline_cutoff]

    results = []
    for corridor in df["corridor"].unique():
        recent_corridor = recent_df[recent_df["corridor"] == corridor]
        baseline_corridor = baseline_df[baseline_df["corridor"] == corridor]

        recent_rate = round((recent_corridor["status"] == "failed").mean() * 100, 1) if len(recent_corridor) > 0 else 0
        baseline_rate = round((baseline_corridor["status"] == "failed").mean() * 100, 1) if len(baseline_corridor) > 0 else 0

        trend_delta = round(recent_rate - baseline_rate, 1)
        if trend_delta > 3:
            trend = "worsening"
        elif trend_delta < -3:
            trend = "improving"
        else:
            trend = "stable"

        results.append({
            "corridor": corridor,
            "recent_failure_rate_pct": recent_rate,
            "baseline_failure_rate_pct": baseline_rate,
            "trend": trend,
            "trend_delta_pct": trend_delta,
            "recent_payment_count": len(recent_corridor)
        })

    results.sort(key=lambda x: x["recent_failure_rate_pct"], reverse=True)

    return {
        "as_of": most_recent_date.strftime("%Y-%m-%d"),
        "recent_window_days": recent_days,
        "baseline_window_days": baseline_days,
        "corridors": results
    }


def compute_cross_merchant_correlation(csv_path="data/synthetic_payments.csv", recent_days=7, baseline_days=30, min_shift_points=5):
    df = pd.read_csv(csv_path)
    df["timestamp"] = pd.to_datetime(df["timestamp"])

    if "merchant_id" not in df.columns:
        return {"signals": []}

    most_recent_date = df["timestamp"].max()
    recent_cutoff = most_recent_date - timedelta(days=recent_days)
    baseline_cutoff = most_recent_date - timedelta(days=baseline_days)

    recent_df = df[df["timestamp"] >= recent_cutoff]
    baseline_df = df[df["timestamp"] >= baseline_cutoff]

    total_merchants = df["merchant_id"].nunique()
    signals = []

    for corridor in df["corridor"].unique():
        affected_merchants = []
        for merchant_id, merchant_name in df[["merchant_id", "merchant_name"]].drop_duplicates().values:
            r = recent_df[(recent_df["corridor"] == corridor) & (recent_df["merchant_id"] == merchant_id)]
            b = baseline_df[(baseline_df["corridor"] == corridor) & (baseline_df["merchant_id"] == merchant_id)]

            if len(r) < 5 or len(b) < 5:
                continue

            r_rate = (r["status"] == "failed").mean() * 100
            b_rate = (b["status"] == "failed").mean() * 100
            delta = r_rate - b_rate

            if abs(delta) >= min_shift_points:
                affected_merchants.append({
                    "merchant_name": merchant_name,
                    "delta_pct": round(delta, 1),
                    "direction": "worsening" if delta > 0 else "improving"
                })

        if len(affected_merchants) >= 3:
            directions = [m["direction"] for m in affected_merchants]
            dominant_direction = max(set(directions), key=directions.count)
            matching = [m for m in affected_merchants if m["direction"] == dominant_direction]

            signals.append({
                "corridor": corridor,
                "direction": dominant_direction,
                "affected_merchant_count": len(matching),
                "total_merchant_count": total_merchants,
                "affected_merchants": matching,
                "likely_cause": "systemic (banking partner or network issue)" if dominant_direction == "worsening" else "systemic improvement (partner fix)"
            })

    return {"signals": signals, "as_of": most_recent_date.strftime("%Y-%m-%d")}


def compute_daily_corridor_trend(csv_path="data/synthetic_payments.csv", days=14):
    """
    Daily failure rate per corridor over the last N days - real time-series
    data for an actual trend chart, not a single frozen number.
    """
    df = pd.read_csv(csv_path)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["date"] = df["timestamp"].dt.date

    most_recent_date = df["timestamp"].max()
    cutoff = most_recent_date - timedelta(days=days)
    recent_df = df[df["timestamp"] >= cutoff]

    daily = recent_df.groupby(["date", "corridor"])["status"].apply(
        lambda x: round((x == "failed").mean() * 100, 1)
    ).reset_index(name="failure_rate_pct")

    dates = sorted(recent_df["date"].unique())
    corridors = sorted(df["corridor"].unique())

    series = {}
    for corridor in corridors:
        series[corridor] = []
        for d in dates:
            match = daily[(daily["date"] == d) & (daily["corridor"] == corridor)]
            rate = float(match["failure_rate_pct"].iloc[0]) if len(match) > 0 else None
            series[corridor].append(rate)

    return {
        "dates": [d.strftime("%m/%d") for d in dates],
        "series": series
    }


def compute_daily_money_flow(csv_path="data/synthetic_payments.csv", batch_results_path="data/batch_simulation_results.csv", days=14):
    """
    Daily at-risk amount vs recovered amount over the last N days - for
    a running money-flow chart.
    """
    df = pd.read_csv(csv_path)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["date"] = df["timestamp"].dt.date

    most_recent_date = df["timestamp"].max()
    cutoff = most_recent_date - timedelta(days=days)
    recent_df = df[df["timestamp"] >= cutoff]

    try:
        batch_df = pd.read_csv(batch_results_path)
        recovered_ids = set(batch_df[batch_df["recovered"] == True]["payment_id"])
    except FileNotFoundError:
        recovered_ids = set()

    dates = sorted(recent_df["date"].unique())
    at_risk_by_day = []
    recovered_by_day = []

    for d in dates:
        day_df = recent_df[recent_df["date"] == d]
        failed_day = day_df[day_df["status"] == "failed"]
        at_risk_by_day.append(round(failed_day["amount_inr"].sum(), 2))
        recovered_day = failed_day[failed_day["payment_id"].isin(recovered_ids)]
        recovered_by_day.append(round(recovered_day["amount_inr"].sum(), 2))

    return {
        "dates": [d.strftime("%m/%d") for d in dates],
        "at_risk_by_day": at_risk_by_day,
        "recovered_by_day": recovered_by_day
    }


def check_anomaly(corridor, actual_duration_minutes, baselines):
    if corridor not in baselines:
        return {"is_anomaly": False, "reason": "No baseline data for this corridor"}

    baseline = baselines[corridor]
    median = baseline["median_minutes"]
    p90 = baseline["p90_minutes"]

    if actual_duration_minutes <= median:
        severity = "normal"
        is_anomaly = False
    elif actual_duration_minutes <= p90:
        severity = "mild"
        is_anomaly = False
    else:
        severity = "severe"
        is_anomaly = True

    deviation_pct = round(((actual_duration_minutes - median) / median) * 100, 1)

    return {
        "is_anomaly": is_anomaly,
        "severity": severity,
        "corridor_median_minutes": round(median, 1),
        "corridor_p90_minutes": round(p90, 1),
        "actual_minutes": actual_duration_minutes,
        "deviation_pct": deviation_pct,
        "corridor_failure_rate": round(baseline["failure_rate"] * 100, 1)
    }
