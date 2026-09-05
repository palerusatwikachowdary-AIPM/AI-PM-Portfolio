"""
rank_actions.py
Ranks recovery actions not just by success probability, but by
EXPECTED RECOVERY VALUE in rupees - the amount likely recovered,
minus the cost of attempting that action and a risk penalty for
the chance it causes harm (e.g. a duplicate charge or customer
friction). This is the difference between "prediction" and actual
decision-making: the system picks the option that maximizes real
money recovered net of cost, not just the one most likely to work.
"""

ALLOWED_ACTIONS = [
    "retry_same_provider",
    "retry_alternative_path",
    "escalate_to_merchant_ops"
]

# Recovery Cost: the operational/provider fee of attempting this action,
# in rupees - a fixed, explainable cost per action type.
ACTION_RECOVERY_COST_INR = {
    "retry_same_provider": 300,
    "retry_alternative_path": 800,
    "escalate_to_merchant_ops": 1500
}

# Harm probability: how often this action itself causes a bad outcome
# (e.g. a duplicate charge, customer confusion, compliance friction).
ACTION_HARM_PROBABILITY = {
    "retry_same_provider": 0.05,
    "retry_alternative_path": 0.08,
    "escalate_to_merchant_ops": 0.02
}

# Harm impact: if harm occurs, what fraction of the payment amount
# does it typically cost the business (refund processing, goodwill, etc.)
ACTION_HARM_IMPACT_PCT = {
    "retry_same_provider": 0.01,
    "retry_alternative_path": 0.02,
    "escalate_to_merchant_ops": 0.005
}


def rank_recovery_actions(failure_reason, corridor_failure_rate, anomaly_severity, amount_inr=0):
    scores = {}

    if failure_reason in ["provider_latency", "network_timeout"]:
        scores["retry_same_provider"] = 35
    elif failure_reason in ["insufficient_funds", "expired_card"]:
        scores["retry_same_provider"] = 15
    else:
        scores["retry_same_provider"] = 50

    if failure_reason in ["provider_latency", "bank_unavailable", "network_timeout"]:
        scores["retry_alternative_path"] = 91
    else:
        scores["retry_alternative_path"] = 60

    scores["escalate_to_merchant_ops"] = 45

    if anomaly_severity == "severe":
        scores["escalate_to_merchant_ops"] += 10

    if corridor_failure_rate > 30:
        scores["retry_alternative_path"] = min(scores["retry_alternative_path"] + 5, 95)

    results = []
    for action, success_pct in scores.items():
        probability = success_pct / 100
        expected_recovered_inr = round(probability * amount_inr, 2)

        recovery_cost_inr = ACTION_RECOVERY_COST_INR[action]
        harm_probability = ACTION_HARM_PROBABILITY[action]
        harm_impact_inr = ACTION_HARM_IMPACT_PCT[action] * amount_inr
        risk_penalty_inr = round(harm_probability * harm_impact_inr, 2)

        net_expected_value_inr = round(expected_recovered_inr - recovery_cost_inr - risk_penalty_inr, 2)

        results.append({
            "action": action,
            "expected_recovery_pct": success_pct,
            "expected_recovered_inr": expected_recovered_inr,
            "recovery_cost_inr": recovery_cost_inr,
            "risk_penalty_inr": risk_penalty_inr,
            "net_expected_value_inr": net_expected_value_inr
        })

    results.sort(key=lambda x: x["net_expected_value_inr"], reverse=True)

    if len(results) > 1:
        results[0]["value_advantage_inr"] = round(results[0]["net_expected_value_inr"] - results[1]["net_expected_value_inr"], 2)
    else:
        results[0]["value_advantage_inr"] = 0

    return results


if __name__ == "__main__":
    print("--- Example: provider latency, severe anomaly, risky corridor, Rs 450,000 payment ---")
    ranking = rank_recovery_actions(
        failure_reason="provider_latency",
        corridor_failure_rate=42.5,
        anomaly_severity="severe",
        amount_inr=450000
    )
    for i, item in enumerate(ranking, 1):
        marker = " [RECOMMENDED]" if i == 1 else ""
        print(f"{i}. {item['action']}: {item['expected_recovery_pct']}% success -> "
              f"Rs {item['expected_recovered_inr']:,.0f} expected recovery "
              f"- Rs {item['recovery_cost_inr']:,.0f} cost - Rs {item['risk_penalty_inr']:,.0f} risk penalty "
              f"= Rs {item['net_expected_value_inr']:,.0f} net value{marker}")
