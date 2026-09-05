"""
rules.py
The deterministic Policy Engine. This NEVER uses AI - it is a fixed
rulebook that decides what actions are even allowed, before any
recommendation is shown to a human. This is what lets the system
confidently say STOP as well as recommend an action.
"""

def evaluate_policy(failure_reason, retry_count, recovery_probability, is_compliance_flagged):
    """
    Takes the situation's facts and returns a decision:
    STOP, ESCALATE, or PROCEED (meaning: ask for merchant approval).
    """

    if failure_reason == "hard_decline":
        return {
            "decision": "STOP",
            "reason": "Hard decline - payment method fundamentally rejected. No safe automated recovery exists."
        }

    if is_compliance_flagged:
        return {
            "decision": "STOP",
            "reason": "Compliance flag raised. Requires manual human review before any action."
        }

    if retry_count >= 2:
        return {
            "decision": "STOP",
            "reason": f"Maximum retry limit reached ({retry_count} attempts). Further automated retries risk annoying the customer or triggering fraud flags."
        }

    if recovery_probability < 70:
        return {
            "decision": "ESCALATE",
            "reason": f"Recovery probability ({recovery_probability}%) is below the 70% confidence threshold. Routing to human ops review rather than risking a low-odds automated action."
        }

    return {
        "decision": "PROCEED",
        "reason": f"Recovery probability ({recovery_probability}%) meets threshold. Eligible for merchant-approved recovery action."
    }

if __name__ == "__main__":
    print("--- Test 1: Hard decline ---")
    print(evaluate_policy(failure_reason="hard_decline", retry_count=0, recovery_probability=90, is_compliance_flagged=False))

    print("\n--- Test 2: Compliance flagged ---")
    print(evaluate_policy(failure_reason="soft_decline", retry_count=0, recovery_probability=90, is_compliance_flagged=True))

    print("\n--- Test 3: Too many retries ---")
    print(evaluate_policy(failure_reason="provider_latency", retry_count=3, recovery_probability=85, is_compliance_flagged=False))

    print("\n--- Test 4: Low recovery probability -> escalate ---")
    print(evaluate_policy(failure_reason="network_timeout", retry_count=0, recovery_probability=45, is_compliance_flagged=False))

    print("\n--- Test 5: Healthy case -> proceed ---")
    print(evaluate_policy(failure_reason="provider_latency", retry_count=1, recovery_probability=91, is_compliance_flagged=False))
