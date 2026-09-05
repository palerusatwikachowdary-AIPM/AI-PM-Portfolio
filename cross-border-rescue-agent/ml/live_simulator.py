"""
live_simulator.py
Generates a fresh synthetic payment "as if" it just happened right now.
Also occasionally generates an INCIDENT BURST - several different
merchants failing on the same corridor within moments of each other,
simulating a real systemic event (e.g. a banking partner degrading).
This is what powers the real-time Incident Detector reliably.
"""

import random
from datetime import datetime
import pandas as pd
from fraud_check import check_compliance

CORRIDORS = [
    ("UK", "India"), ("USA", "India"), ("UAE", "India"),
    ("Singapore", "India"), ("Germany", "India"), ("Australia", "India")
]
PROVIDERS = ["Visa", "Mastercard", "SWIFT", "Local_Bank_Transfer"]

CORRIDOR_RISK = {
    "UK -> India": 0.12, "USA -> India": 0.10, "UAE -> India": 0.30,
    "Singapore -> India": 0.15, "Germany -> India": 0.08, "Australia -> India": 0.18
}
PROVIDER_RISK_MULTIPLIER = {
    "Visa": 0.8, "Mastercard": 0.9, "SWIFT": 1.4, "Local_Bank_Transfer": 1.6
}

_live_counter = 0

def _score_payment(risk_model, encoders, feature_columns, corridor, provider, amount, hour):
    is_late_night = 1 if hour >= 23 or hour <= 4 else 0
    is_large_amount = 1 if amount > 300000 else 0
    corridor_encoded = encoders["corridor"].transform([corridor])[0]
    provider_encoded = encoders["provider"].transform([provider])[0]
    input_data = pd.DataFrame([{
        "corridor_encoded": corridor_encoded, "provider_encoded": provider_encoded,
        "amount_inr": amount, "hour_of_day": hour,
        "is_late_night": is_late_night, "is_large_amount": is_large_amount
    }])[feature_columns]
    return round(risk_model.predict_proba(input_data)[0][1] * 100, 1)


def generate_live_payment(risk_model, encoders, feature_columns, merchants, merchant_profiles):
    global _live_counter
    _live_counter += 1

    origin, destination = random.choice(CORRIDORS)
    corridor = f"{origin} -> {destination}"
    provider = random.choice(PROVIDERS)
    amount = round(random.uniform(500, 500000), 2)
    now = datetime.now()
    hour = now.hour

    base_risk = CORRIDOR_RISK[corridor]
    provider_mult = PROVIDER_RISK_MULTIPLIER[provider]
    time_mult = 1.6 if hour >= 23 or hour <= 4 else 1.0
    amount_mult = 1.3 if amount > 300000 else 1.0
    final_risk = min(base_risk * provider_mult * time_mult * amount_mult, 0.85)
    is_failure = random.random() < final_risk
    status = "failed" if is_failure else "success"

    risk_score = _score_payment(risk_model, encoders, feature_columns, corridor, provider, amount, hour)
    merchant = random.choice(merchants)
    profile = merchant_profiles.get(merchant["id"])
    compliance_result = check_compliance(corridor, amount, hour, profile)

    return {
        "payment_id": f"LIVE_{_live_counter:05d}",
        "corridor": corridor,
        "provider": provider,
        "amount_inr": round(amount, 2),
        "status": status,
        "risk_score": risk_score,
        "merchant_id": merchant["id"],
        "merchant_name": merchant["name"],
        "timestamp": now.strftime("%H:%M:%S"),
        "compliance_flags": compliance_result["flags"],
        "compliance_risk_level": compliance_result["risk_level"]
    }


def generate_incident_burst(risk_model, encoders, feature_columns, merchants, merchant_profiles):
    """
    Simulates a real systemic event: several DIFFERENT merchants all
    failing on the SAME corridor, through the SAME provider mostly,
    within moments of each other.
    """
    global _live_counter

    origin, destination = random.choice(CORRIDORS)
    corridor = f"{origin} -> {destination}"
    now = datetime.now()
    hour = now.hour
    culprit_provider = random.choice(PROVIDERS)

    num_affected = min(random.randint(3, 5), len(merchants))
    affected_merchants = random.sample(merchants, k=num_affected)

    events = []
    for merchant in affected_merchants:
        _live_counter += 1
        provider = culprit_provider if random.random() < 0.8 else random.choice(PROVIDERS)
        amount = round(random.uniform(50000, 490000), 2)
        risk_score = max(_score_payment(risk_model, encoders, feature_columns, corridor, provider, amount, hour), 65.0)
        profile = merchant_profiles.get(merchant["id"])
        compliance_result = check_compliance(corridor, amount, hour, profile)

        events.append({
            "payment_id": f"LIVE_{_live_counter:05d}",
            "corridor": corridor,
            "provider": provider,
            "amount_inr": amount,
            "status": "failed",
            "risk_score": risk_score,
            "merchant_id": merchant["id"],
            "merchant_name": merchant["name"],
            "timestamp": now.strftime("%H:%M:%S"),
            "compliance_flags": compliance_result["flags"],
            "compliance_risk_level": compliance_result["risk_level"]
        })

    return events
