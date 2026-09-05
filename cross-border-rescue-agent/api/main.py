"""
main.py
The FastAPI backend that ties together every piece we have built.
The background live-payment generator now occasionally produces an
INCIDENT BURST, and a new endpoint detects and scores real-time
incidents from evidence - merchant spread, provider concentration,
time clustering, and corridor deviation - not a single threshold.
"""

import os
import sys
import asyncio
import random
import joblib
import pandas as pd
from datetime import datetime
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv
import razorpay

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "ml"))
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "diagnosis"))
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "policy"))
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "recovery"))

from anomaly_engine import compute_corridor_baselines, check_anomaly, compute_rolling_corridor_risk, compute_cross_merchant_correlation, compute_daily_corridor_trend, compute_daily_money_flow
from llm_diagnose import diagnose_payment
from platform_briefing import generate_platform_briefing
from live_simulator import generate_live_payment, generate_incident_burst
from incident_detector import detect_incidents
from fraud_check import build_merchant_profile, check_compliance
from rules import evaluate_policy
from rank_actions import rank_recovery_actions
from route_optimizer import recommend_best_route

load_dotenv()

app = FastAPI(title="Cross-Border Payment Rescue Agent API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

risk_model = joblib.load("ml/risk_model.pkl")
encoders = joblib.load("ml/encoders.pkl")
feature_columns = joblib.load("ml/feature_columns.pkl")
baselines = compute_corridor_baselines()

razorpay_client = razorpay.Client(auth=(os.getenv("RAZORPAY_KEY_ID"), os.getenv("RAZORPAY_KEY_SECRET")))
payments_df = pd.read_csv("data/synthetic_payments.csv")

try:
    batch_results_df = pd.read_csv("data/batch_simulation_results.csv")
except FileNotFoundError:
    batch_results_df = None

DEMO_USERS = {
    "meridian": {"password": "merchant123", "role": "merchant", "merchant_id": "MER_001", "display_name": "Meridian Exports"},
    "northwind": {"password": "merchant123", "role": "merchant", "merchant_id": "MER_002", "display_name": "Northwind Textiles"},
    "bluepeak": {"password": "merchant123", "role": "merchant", "merchant_id": "MER_003", "display_name": "Bluepeak Freelance Hub"},
    "sundar": {"password": "merchant123", "role": "merchant", "merchant_id": "MER_004", "display_name": "Sundar Agro Traders"},
    "coastal": {"password": "merchant123", "role": "merchant", "merchant_id": "MER_005", "display_name": "Coastal Software Services"},
    "razorpay_ops": {"password": "internal123", "role": "internal", "merchant_id": None, "display_name": "Razorpay Risk Ops"},
}

MERCHANTS_LIST = [
    {"id": "MER_001", "name": "Meridian Exports"},
    {"id": "MER_002", "name": "Northwind Textiles"},
    {"id": "MER_003", "name": "Bluepeak Freelance Hub"},
    {"id": "MER_004", "name": "Sundar Agro Traders"},
    {"id": "MER_005", "name": "Coastal Software Services"},
]

MERCHANT_PROFILES = {m["id"]: build_merchant_profile(m["id"], payments_df) for m in MERCHANTS_LIST}

live_feed = []
live_generated_total = 0
live_failed_amount_total = 0.0
compliance_queue = []


async def live_payment_generator():
    global live_generated_total, live_failed_amount_total
    while True:
        await asyncio.sleep(10)

        if random.random() < 0.18:
            burst_events = generate_incident_burst(risk_model, encoders, feature_columns, MERCHANTS_LIST, MERCHANT_PROFILES)
            for payment in burst_events:
                payment["source"] = "simulated"
                live_feed.insert(0, payment)
                live_generated_total += 1
                live_failed_amount_total += payment["amount_inr"]
                if payment["compliance_risk_level"] != "none":
                    compliance_queue.insert(0, payment)
        else:
            num_new = random.randint(2, 5)
            for _ in range(num_new):
                payment = generate_live_payment(risk_model, encoders, feature_columns, MERCHANTS_LIST, MERCHANT_PROFILES)
                payment["source"] = "simulated"
                live_feed.insert(0, payment)
                live_generated_total += 1
                if payment["status"] == "failed":
                    live_failed_amount_total += payment["amount_inr"]
                if payment["compliance_risk_level"] != "none":
                    compliance_queue.insert(0, payment)

        del live_feed[80:]
        del compliance_queue[30:]


@app.on_event("startup")
async def start_background_tasks():
    asyncio.create_task(live_payment_generator())


class LoginRequest(BaseModel):
    username: str
    password: str


class PaymentCheckRequest(BaseModel):
    payment_id: str
    corridor: str
    provider: str
    amount_inr: float
    hour_of_day: int
    actual_duration_minutes: float
    retry_count: int = 0
    is_compliance_flagged: bool = False
    merchant_id: str = None


class CreateOrderRequest(BaseModel):
    amount_inr: float


class RouteRequest(BaseModel):
    corridor: str
    amount_inr: float
    hour_of_day: int


class RazorpayResultRequest(BaseModel):
    order_id: str
    payment_id: str
    status: str
    amount_inr: float
    corridor: str = "UK -> India"


def build_platform_overview():
    historical_total_payments = len(payments_df)
    failed_df = payments_df[payments_df["status"] == "failed"]
    historical_at_risk = round(failed_df["amount_inr"].sum(), 2)

    total_recovered = 0.0
    if batch_results_df is not None:
        total_recovered = round(batch_results_df[batch_results_df["recovered"] == True]["amount_inr"].sum(), 2)

    total_payments = historical_total_payments + live_generated_total
    total_at_risk = round(historical_at_risk + live_failed_amount_total, 2)
    recovery_rate_pct = round((total_recovered / total_at_risk) * 100, 1) if total_at_risk > 0 else 0

    leaderboard = []
    for merchant_id, group in payments_df.groupby("merchant_id"):
        failed = group[group["status"] == "failed"]
        at_risk = failed["amount_inr"].sum()
        leaderboard.append({
            "merchant_id": merchant_id,
            "merchant_name": group["merchant_name"].iloc[0],
            "total_payments": len(group),
            "failed_payments": len(failed),
            "failure_rate_pct": round((len(failed) / len(group)) * 100, 1),
            "amount_at_risk_inr": round(at_risk, 2)
        })
    leaderboard.sort(key=lambda x: x["amount_at_risk_inr"], reverse=True)

    return {
        "total_payments": total_payments,
        "total_failed": len(failed_df),
        "total_at_risk_inr": total_at_risk,
        "total_recovered_inr": total_recovered,
        "recovery_rate_pct": recovery_rate_pct,
        "merchant_leaderboard": leaderboard,
        "corridor_failure_rates": baselines
    }


def build_policy_accuracy():
    if batch_results_df is None:
        return None
    total_decisions = len(batch_results_df)
    stopped = batch_results_df[batch_results_df["policy_decision"] == "STOP"]
    escalated = batch_results_df[batch_results_df["policy_decision"] == "ESCALATE"]
    proceeded = batch_results_df[batch_results_df["policy_decision"] == "PROCEED"]
    proceeded_recovered = proceeded[proceeded["recovered"] == True]
    proceeded_false_positive = proceeded[proceeded["recovered"] == False]
    proceed_accuracy_pct = round((len(proceeded_recovered) / len(proceeded)) * 100, 1) if len(proceeded) > 0 else 0
    false_positive_cost = round(proceeded_false_positive["amount_inr"].sum() * 0.02, 2)

    return {
        "total_decisions": total_decisions,
        "breakdown": {
            "stop": {"count": len(stopped), "pct": round(len(stopped) / total_decisions * 100, 1)},
            "escalate": {"count": len(escalated), "pct": round(len(escalated) / total_decisions * 100, 1)},
            "proceed": {"count": len(proceeded), "pct": round(len(proceeded) / total_decisions * 100, 1)}
        },
        "proceed_accuracy_pct": proceed_accuracy_pct,
        "proceed_recovered_count": len(proceeded_recovered),
        "proceed_false_positive_count": len(proceeded_false_positive),
        "false_positive_cost_inr": false_positive_cost,
        "false_positive_avg_inr": round(false_positive_cost / len(proceeded_false_positive), 2) if len(proceeded_false_positive) > 0 else 0
    }


@app.get("/")
def health_check():
    return {"status": "running", "message": "Cross-Border Payment Rescue Agent API is live"}


@app.post("/api/auth/login")
def login(req: LoginRequest):
    user = DEMO_USERS.get(req.username.lower().strip())
    if not user or user["password"] != req.password:
        return {"success": False, "error": "Invalid username or password"}
    return {
        "success": True,
        "role": user["role"],
        "merchant_id": user["merchant_id"],
        "display_name": user["display_name"]
    }


@app.get("/api/corridors/baselines")
def get_baselines():
    return baselines


@app.get("/api/corridors/rolling-risk")
def get_rolling_risk():
    return compute_rolling_corridor_risk()


@app.get("/api/corridors/daily-trend")
def get_daily_trend():
    return compute_daily_corridor_trend()


@app.get("/api/platform/money-flow")
def get_money_flow():
    return compute_daily_money_flow()


@app.get("/api/platform/correlation")
def get_correlation():
    return compute_cross_merchant_correlation()


@app.get("/api/platform/incident-check")
def get_incident_check():
    """Real-time, evidence-backed incident detection from the live feed."""
    return detect_incidents(live_feed, baselines)


@app.get("/api/platform/compliance-queue")
def get_compliance_queue():
    return {"queue": compliance_queue[:15], "total_flagged": len(compliance_queue)}


@app.get("/api/merchants/{merchant_id}/stats")
def get_merchant_stats(merchant_id: str):
    merchant_data = payments_df[payments_df["merchant_id"] == merchant_id]
    if len(merchant_data) == 0:
        return {"error": "Merchant not found"}
    total_payments = len(merchant_data)
    failed = merchant_data[merchant_data["status"] == "failed"]
    total_at_risk = failed["amount_inr"].sum()
    corridor_breakdown = merchant_data.groupby("corridor")["status"].apply(
        lambda x: round((x == "failed").mean() * 100, 1)
    ).to_dict()
    return {
        "merchant_id": merchant_id,
        "merchant_name": merchant_data["merchant_name"].iloc[0],
        "total_payments": total_payments,
        "failed_payments": len(failed),
        "total_at_risk_inr": round(total_at_risk, 2),
        "corridor_failure_rates": corridor_breakdown
    }


@app.get("/api/platform/overview")
def get_platform_overview():
    return build_platform_overview()


@app.get("/api/platform/policy-accuracy")
def get_policy_accuracy():
    result = build_policy_accuracy()
    if result is None:
        return {"error": "No batch simulation results found. Run run_batch_simulation.py first."}
    return result


@app.get("/api/platform/briefing")
def get_platform_briefing():
    overview = build_platform_overview()
    rolling = compute_rolling_corridor_risk()
    accuracy = build_policy_accuracy()
    if accuracy is None:
        return {"briefing": "Not enough data yet to generate a briefing."}
    briefing_text = generate_platform_briefing(overview, rolling, accuracy)
    return {"briefing": briefing_text}


@app.get("/api/platform/live-feed")
def get_live_feed():
    return {
        "events": live_feed[:10],
        "total_live_generated": live_generated_total,
        "server_time": datetime.now().strftime("%H:%M:%S")
    }


@app.post("/api/route/recommend")
def recommend_route(req: RouteRequest):
    return recommend_best_route(req.corridor, req.amount_inr, req.hour_of_day)


@app.post("/api/razorpay/create-order")
def create_order(req: CreateOrderRequest):
    order = razorpay_client.order.create(data={"amount": int(req.amount_inr * 100), "currency": "INR", "payment_capture": 1})
    return {"order_id": order["id"], "amount": order["amount"], "currency": order["currency"], "key_id": os.getenv("RAZORPAY_KEY_ID")}


@app.post("/api/razorpay/record-payment")
def record_razorpay_payment(req: RazorpayResultRequest):
    global live_generated_total, live_failed_amount_total

    hour = datetime.now().hour
    is_late_night = 1 if hour >= 23 or hour <= 4 else 0
    is_large_amount = 1 if req.amount_inr > 300000 else 0
    corridor_encoded = encoders["corridor"].transform([req.corridor])[0]
    provider_encoded = encoders["provider"].transform(["Visa"])[0]

    input_data = pd.DataFrame([{
        "corridor_encoded": corridor_encoded, "provider_encoded": provider_encoded,
        "amount_inr": req.amount_inr, "hour_of_day": hour,
        "is_late_night": is_late_night, "is_large_amount": is_large_amount
    }])[feature_columns]
    risk_score = round(risk_model.predict_proba(input_data)[0][1] * 100, 1)

    event = {
        "payment_id": req.payment_id,
        "corridor": req.corridor,
        "provider": "Razorpay Checkout (real)",
        "amount_inr": req.amount_inr,
        "status": req.status,
        "risk_score": risk_score,
        "merchant_id": "MER_001",
        "merchant_name": "Live Demo - Real Razorpay Payment",
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "compliance_flags": [],
        "compliance_risk_level": "none",
        "source": "razorpay_live"
    }

    live_feed.insert(0, event)
    live_generated_total += 1
    if req.status == "failed":
        live_failed_amount_total += req.amount_inr
    del live_feed[80:]

    return {"success": True, "logged_event": event}


@app.post("/api/payments/check")
def check_payment(req: PaymentCheckRequest):
    corridor_encoded = encoders["corridor"].transform([req.corridor])[0]
    provider_encoded = encoders["provider"].transform([req.provider])[0]
    is_late_night = 1 if req.hour_of_day >= 23 or req.hour_of_day <= 4 else 0
    is_large_amount = 1 if req.amount_inr > 300000 else 0

    input_data = pd.DataFrame([{
        "corridor_encoded": corridor_encoded, "provider_encoded": provider_encoded,
        "amount_inr": req.amount_inr, "hour_of_day": req.hour_of_day,
        "is_late_night": is_late_night, "is_large_amount": is_large_amount
    }])[feature_columns]

    baseline_risk_score = round(risk_model.predict_proba(input_data)[0][1] * 100, 1)
    anomaly_result = check_anomaly(req.corridor, req.actual_duration_minutes, baselines)

    severity = anomaly_result.get("severity", "normal")
    if severity == "severe":
        boost = 45
    elif severity == "mild":
        boost = 20
    else:
        boost = 0
    current_risk_score = min(round(baseline_risk_score + boost, 1), 97.0)

    diagnosis_text = None
    if anomaly_result.get("is_anomaly"):
        diagnosis_text = diagnose_payment(
            payment_id=req.payment_id, corridor=req.corridor, provider=req.provider,
            risk_score=current_risk_score, anomaly_result=anomaly_result
        )

    compliance_result = {"flags": [], "risk_level": "none", "recommendation": "no_action"}
    if req.merchant_id and req.merchant_id in MERCHANT_PROFILES:
        compliance_result = check_compliance(
            req.corridor, req.amount_inr, req.hour_of_day, MERCHANT_PROFILES[req.merchant_id]
        )

    is_flagged = req.is_compliance_flagged or compliance_result["risk_level"] == "high"

    recovery_probability = 91 if anomaly_result.get("is_anomaly") else 95
    policy_result = evaluate_policy(
        failure_reason="provider_latency" if anomaly_result.get("is_anomaly") else None,
        retry_count=req.retry_count, recovery_probability=recovery_probability,
        is_compliance_flagged=is_flagged
    )

    what_if_routes = recommend_best_route(req.corridor, req.amount_inr, req.hour_of_day)
    current_provider_entry = next((r for r in what_if_routes["ranked_routes"] if r["provider"] == req.provider), None)
    current_provider_risk_pct = current_provider_entry["predicted_risk_pct"] if current_provider_entry else baseline_risk_score
    best_provider = what_if_routes["recommended_provider"]
    best_provider_risk_pct = what_if_routes["recommended_risk_pct"]
    what_if = {
        "current_provider": req.provider,
        "current_provider_risk_pct": current_provider_risk_pct,
        "best_alternative_provider": best_provider,
        "best_alternative_risk_pct": best_provider_risk_pct,
        "provider_switch_reduction_pct": round(current_provider_risk_pct - best_provider_risk_pct, 1) if best_provider != req.provider else 0,
        "timing_suggestion": what_if_routes.get("timing_suggestion")
    }

    recovery_ranking = None
    if policy_result["decision"] == "PROCEED":
        recovery_ranking = rank_recovery_actions(
            failure_reason="provider_latency",
            corridor_failure_rate=anomaly_result.get("corridor_failure_rate", 0),
            anomaly_severity=severity,
            amount_inr=req.amount_inr
        )

    return {
        "payment_id": req.payment_id,
        "baseline_risk_score": baseline_risk_score,
        "risk_score": current_risk_score,
        "anomaly": anomaly_result,
        "diagnosis": diagnosis_text,
        "compliance": compliance_result,
        "policy_decision": policy_result,
        "recovery_ranking": recovery_ranking
    ,
        "what_if": what_if
    }

@app.get("/api/merchants/{merchant_id}/monthly-summary")
def get_monthly_summary(merchant_id: str):
    """This merchant's recovery performance over the last 30 days."""
    cutoff = pd.Timestamp.now() - pd.Timedelta(days=30)
    merchant_data = payments_df[payments_df["merchant_id"] == merchant_id].copy()
    merchant_data["timestamp"] = pd.to_datetime(merchant_data["timestamp"])
    recent = merchant_data[merchant_data["timestamp"] >= cutoff]

    total_payments = len(recent)
    failed = recent[recent["status"] == "failed"]
    total_at_risk = round(failed["amount_inr"].sum(), 2)

    total_recovered = 0.0
    if batch_results_df is not None and len(failed) > 0:
        merchant_failed_ids = set(failed["payment_id"])
        recovered_rows = batch_results_df[
            (batch_results_df["payment_id"].isin(merchant_failed_ids)) &
            (batch_results_df["recovered"] == True)
        ]
        total_recovered = round(recovered_rows["amount_inr"].sum(), 2)

    recovery_rate_pct = round((total_recovered / total_at_risk) * 100, 1) if total_at_risk > 0 else 0

    return {
        "merchant_id": merchant_id,
        "window_days": 30,
        "total_payments": total_payments,
        "failed_payments": len(failed),
        "total_at_risk_inr": total_at_risk,
        "total_recovered_inr": total_recovered,
        "recovery_rate_pct": recovery_rate_pct
    }


@app.get("/api/merchants/{merchant_id}/alerts")
def get_merchant_alerts(merchant_id: str):
    """Smart alerts for this merchant - recent failures, compliance flags, worsening corridors."""
    alerts = []
    cutoff = pd.Timestamp.now() - pd.Timedelta(days=7)
    merchant_data = payments_df[payments_df["merchant_id"] == merchant_id].copy()
    merchant_data["timestamp"] = pd.to_datetime(merchant_data["timestamp"])
    recent = merchant_data[merchant_data["timestamp"] >= cutoff]
    recent_failed = recent[recent["status"] == "failed"]

    if len(recent_failed) > 0:
        worst_corridor = recent_failed["corridor"].value_counts().idxmax()
        worst_count = recent_failed["corridor"].value_counts().max()
        alerts.append({
            "type": "recent_failures",
            "severity": "warning",
            "message": f"{worst_count} payment(s) failed on {worst_corridor} in the last 7 days."
        })

    live_flags = [e for e in compliance_queue if e.get("merchant_id") == merchant_id]
    if live_flags:
        alerts.append({
            "type": "compliance",
            "severity": "high",
            "message": f"{len(live_flags)} payment(s) flagged for compliance review this session."
        })

    if len(recent_failed) > 0:
        merchant_corridors = set(recent_failed["corridor"])
        rolling = compute_rolling_corridor_risk()
        for c in rolling["corridors"]:
            if c["corridor"] in merchant_corridors and c["trend"] == "worsening":
                alerts.append({
                    "type": "corridor_trend",
                    "severity": "warning",
                    "message": f"{c['corridor']} is currently worsening platform-wide ({c['recent_failure_rate_pct']}% vs {c['baseline_failure_rate_pct']}% baseline) - your recent payments may be affected."
                })

    return {"alerts": alerts, "count": len(alerts)}


app.mount("/checkout", StaticFiles(directory="razorpay", html=True), name="checkout")
