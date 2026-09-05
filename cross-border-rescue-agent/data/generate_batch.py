"""
generate_batch.py (v4)
Creates FAKE cross-border payments WITH realistic risk patterns,
at scale (20,000 payments, 60-day spread). Now also injects two
deliberate RECENT shifts so the rolling risk trend feature has
something real to show:
  - UAE -> India: risk spikes in the last 5 days (simulating a
    banking partner starting to degrade)
  - UK -> India: risk drops in the last 5 days (simulating a fix
    that worked)
"""

import random
import pandas as pd
from datetime import datetime, timedelta

random.seed(42)

CORRIDORS = [
    ("UK", "India"), ("USA", "India"), ("UAE", "India"),
    ("Singapore", "India"), ("Germany", "India"), ("Australia", "India")
]

PROVIDERS = ["Visa", "Mastercard", "SWIFT", "Local_Bank_Transfer"]

FAILURE_REASONS = [
    "insufficient_funds", "provider_latency", "bank_unavailable",
    "expired_card", "network_timeout", "soft_decline", "hard_decline",
    "compliance_flag"
]

CORRIDOR_RISK = {
    "UK -> India": 0.12,
    "USA -> India": 0.10,
    "UAE -> India": 0.30,
    "Singapore -> India": 0.15,
    "Germany -> India": 0.08,
    "Australia -> India": 0.18
}

PROVIDER_RISK_MULTIPLIER = {
    "Visa": 0.8,
    "Mastercard": 0.9,
    "SWIFT": 1.4,
    "Local_Bank_Transfer": 1.6
}

# Deliberate recent shifts (last 5 days only) to make trend detection real
RECENT_SHIFT_DAYS = 5
RECENT_SHIFT_MULTIPLIER = {
    "UAE -> India": 1.8,   # worsening - simulates a degrading banking partner
    "UK -> India": 0.4     # improving - simulates a recent fix
}

def generate_one_payment(payment_number):
    origin, destination = random.choice(CORRIDORS)
    corridor = f"{origin} -> {destination}"
    provider = random.choice(PROVIDERS)
    amount = round(random.uniform(500, 500000), 2)

    days_ago = random.randint(0, 60)
    hour = random.randint(0, 23)
    timestamp = datetime.now() - timedelta(days=days_ago, hours=hour)

    base_risk = CORRIDOR_RISK[corridor]
    provider_mult = PROVIDER_RISK_MULTIPLIER[provider]
    time_mult = 1.6 if hour >= 23 or hour <= 4 else 1.0
    amount_mult = 1.3 if amount > 300000 else 1.0

    recent_shift_mult = 1.0
    if days_ago <= RECENT_SHIFT_DAYS and corridor in RECENT_SHIFT_MULTIPLIER:
        recent_shift_mult = RECENT_SHIFT_MULTIPLIER[corridor]

    final_risk = min(base_risk * provider_mult * time_mult * amount_mult * recent_shift_mult, 0.9)
    is_failure = random.random() < final_risk

    if is_failure:
        failure_reason = random.choice(FAILURE_REASONS)
        status = "failed"
        processing_duration_minutes = round(random.uniform(5, 180), 1)
    else:
        failure_reason = None
        status = "success"
        processing_duration_minutes = round(random.uniform(1, 15), 1)

    retry_eligible = failure_reason not in ["hard_decline", "compliance_flag", None]

    return {
        "payment_id": f"RP_{100000 + payment_number}",
        "corridor": corridor,
        "origin_country": origin,
        "destination_country": destination,
        "provider": provider,
        "amount_inr": amount,
        "timestamp": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
        "hour_of_day": timestamp.hour,
        "status": status,
        "failure_reason": failure_reason,
        "processing_duration_minutes": processing_duration_minutes,
        "retry_eligible": retry_eligible
    }

def generate_batch(number_of_payments=20000):
    payments = [generate_one_payment(i) for i in range(number_of_payments)]
    return pd.DataFrame(payments)

if __name__ == "__main__":
    print("Generating synthetic payment batch (20,000 payments, with recent trend shifts)...")
    df = generate_batch(20000)

    output_path = "data/synthetic_payments.csv"
    df.to_csv(output_path, index=False)

    print(f"Done! {len(df)} payments saved to {output_path}")
    print("\nStatus breakdown:")
    print(df['status'].value_counts())
    print("\nFailure rate by corridor (all-time):")
    print(df.groupby('corridor')['status'].apply(lambda x: (x == 'failed').mean().round(3)))
