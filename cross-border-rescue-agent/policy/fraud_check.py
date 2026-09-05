"""
fraud_check.py
A deterministic, explainable compliance/fraud screening layer.
This NEVER blocks a payment by itself - it only flags patterns worth
a human reviewing, with a clear, stated reason for every flag. This
mirrors the Policy Engine's philosophy: no black-box accusations,
just transparent pattern detection.
"""

import pandas as pd

LATE_NIGHT_HOURS = list(range(23, 24)) + list(range(0, 5))
LARGE_AMOUNT_THRESHOLD = 300000
RARE_CORRIDOR_THRESHOLD_PCT = 5.0

def build_merchant_profile(merchant_id, payments_df):
    """
    Builds a simple statistical profile of a merchant's normal behavior,
    used as the baseline to detect what's UNUSUAL for them specifically -
    not a generic threshold, but relative to their own history.
    """
    merchant_data = payments_df[payments_df["merchant_id"] == merchant_id]
    if len(merchant_data) == 0:
        return None

    mean_amount = merchant_data["amount_inr"].mean()
    std_amount = merchant_data["amount_inr"].std()

    corridor_counts = merchant_data["corridor"].value_counts(normalize=True) * 100
    corridor_freq_pct = corridor_counts.to_dict()

    return {
        "mean_amount": mean_amount,
        "std_amount": std_amount if not pd.isna(std_amount) else 0,
        "corridor_freq_pct": corridor_freq_pct
    }


def check_compliance(corridor, amount_inr, hour_of_day, merchant_profile):
    """
    Checks a payment against the merchant's own normal behavior and
    returns any triggered flags, each with a plain-English reason.
    This is advisory only - it queues for human review, it never
    blocks or accuses on its own.
    """
    flags = []

    if merchant_profile is None:
        return {"flags": [], "risk_level": "none", "recommendation": "no_action"}

    mean_amount = merchant_profile["mean_amount"]
    std_amount = merchant_profile["std_amount"]

    if std_amount > 0 and amount_inr > mean_amount + (3 * std_amount):
        flags.append({
            "flag": "unusual_amount",
            "reason": f"Amount is far larger than this merchant's typical payment (avg Rs {mean_amount:,.0f})"
        })
    elif amount_inr > mean_amount * 4 and mean_amount > 0:
        flags.append({
            "flag": "unusual_amount",
            "reason": f"Amount is over 4x this merchant's typical payment size (avg Rs {mean_amount:,.0f})"
        })

    corridor_pct = merchant_profile["corridor_freq_pct"].get(corridor, 0)
    if corridor_pct < RARE_CORRIDOR_THRESHOLD_PCT:
        flags.append({
            "flag": "rare_corridor_for_merchant",
            "reason": f"This merchant rarely uses this corridor (only {corridor_pct:.1f}% of their history)"
        })

    if hour_of_day in LATE_NIGHT_HOURS and amount_inr > LARGE_AMOUNT_THRESHOLD:
        flags.append({
            "flag": "late_night_large_amount",
            "reason": "Large payment initiated during late-night hours - a common fraud pattern"
        })

    if len(flags) >= 2:
        risk_level = "high"
        recommendation = "queue_for_review"
    elif len(flags) == 1:
        risk_level = "medium"
        recommendation = "queue_for_review"
    else:
        risk_level = "none"
        recommendation = "no_action"

    return {"flags": flags, "risk_level": risk_level, "recommendation": recommendation}


if __name__ == "__main__":
    payments_df = pd.read_csv("data/synthetic_payments.csv")

    print("--- Testing compliance check for MER_001 ---")
    profile = build_merchant_profile("MER_001", payments_df)
    print(f"Merchant profile: avg amount Rs {profile['mean_amount']:,.0f}, std Rs {profile['std_amount']:,.0f}")

    print("\n--- Test: a huge, rare-corridor, late-night payment ---")
    result = check_compliance(corridor="UAE -> India", amount_inr=490000, hour_of_day=2, merchant_profile=profile)
    print(result)

    print("\n--- Test: a normal-looking payment ---")
    result2 = check_compliance(corridor="UK -> India", amount_inr=50000, hour_of_day=14, merchant_profile=profile)
    print(result2)
