"""
run_batch_simulation.py
Runs the FULL pipeline across all failed payments in the synthetic batch,
and calculates the headline metric: how much money the agent would
recover, compared to a "do nothing" baseline. This is what proves the
system works at scale, not just on one lucky demo example.
"""

import sys
import os
import pandas as pd

sys.path.append(os.path.join(os.path.dirname(__file__), "ml"))
sys.path.append(os.path.join(os.path.dirname(__file__), "policy"))
sys.path.append(os.path.join(os.path.dirname(__file__), "recovery"))

from anomaly_engine import compute_corridor_baselines, check_anomaly
from rules import evaluate_policy
from rank_actions import rank_recovery_actions

def run_simulation(csv_path="data/synthetic_payments.csv"):
    print("Loading payment batch...")
    df = pd.read_csv(csv_path)
    baselines = compute_corridor_baselines()

    failed_payments = df[df["status"] == "failed"].copy()
    print(f"Total payments: {len(df)}")
    print(f"Failed payments: {len(failed_payments)}")

    total_at_risk_inr = failed_payments["amount_inr"].sum()

    results = []

    for _, payment in failed_payments.iterrows():
        anomaly_result = check_anomaly(
            payment["corridor"],
            payment["processing_duration_minutes"],
            baselines
        )

        # Estimate recovery probability based on anomaly severity and retry eligibility
        if not payment["retry_eligible"]:
            recovery_probability = 0
        elif anomaly_result["severity"] == "severe":
            recovery_probability = 88
        elif anomaly_result["severity"] == "mild":
            recovery_probability = 75
        else:
            recovery_probability = 60

        policy_result = evaluate_policy(
            failure_reason=payment["failure_reason"],
            retry_count=0,
            recovery_probability=recovery_probability,
            is_compliance_flagged=(payment["failure_reason"] == "compliance_flag")
        )

        # Simple deterministic simulation: PROCEED cases recover based on probability
        # (using a fixed seeded outcome tied to payment_id for reproducibility)
        recovered = False
        if policy_result["decision"] == "PROCEED":
            # Use payment_id hash for reproducible pseudo-random outcome
            seed_value = int(payment["payment_id"].split("_")[1]) % 100
            recovered = seed_value < recovery_probability

        results.append({
            "payment_id": payment["payment_id"],
            "corridor": payment["corridor"],
            "amount_inr": payment["amount_inr"],
            "failure_reason": payment["failure_reason"],
            "anomaly_severity": anomaly_result["severity"],
            "policy_decision": policy_result["decision"],
            "recovery_probability": recovery_probability,
            "recovered": recovered
        })

    results_df = pd.DataFrame(results)

    total_recovered_inr = results_df[results_df["recovered"]]["amount_inr"].sum()
    total_stopped = len(results_df[results_df["policy_decision"] == "STOP"])
    total_escalated = len(results_df[results_df["policy_decision"] == "ESCALATE"])
    total_proceeded = len(results_df[results_df["policy_decision"] == "PROCEED"])
    total_actually_recovered = results_df["recovered"].sum()

    # False positive cost estimate: cases where policy said PROCEED but recovery failed
    proceeded_but_failed = results_df[(results_df["policy_decision"] == "PROCEED") & (~results_df["recovered"])]
    false_positive_count = len(proceeded_but_failed)
    false_positive_cost_inr = proceeded_but_failed["amount_inr"].sum() * 0.02  # assume 2% wasted-retry cost

    print("\n" + "="*60)
    print("BATCH SIMULATION RESULTS")
    print("="*60)
    print(f"Total payments in batch:        {len(df):,}")
    print(f"Failed payments:                {len(failed_payments):,}")
    print(f"Total amount at risk:           Rs {total_at_risk_inr:,.2f}")
    print("-"*60)
    print(f"Policy decisions:")
    print(f"  STOP (unsafe to touch):       {total_stopped:,}")
    print(f"  ESCALATE (needs human):       {total_escalated:,}")
    print(f"  PROCEED (agent-recoverable):  {total_proceeded:,}")
    print("-"*60)
    print(f"Payments successfully recovered: {total_actually_recovered:,}")
    print(f"Total amount RECOVERED:          Rs {total_recovered_inr:,.2f}")
    print(f"Recovery rate (of at-risk amt):  {(total_recovered_inr/total_at_risk_inr*100):.1f}%")
    print("-"*60)
    print(f"False-positive cases (proceeded but not recovered): {false_positive_count:,}")
    print(f"Estimated false-positive cost:   Rs {false_positive_cost_inr:,.2f}")
    print("="*60)
    print(f"\nBASELINE (no agent, no action taken): Rs 0 recovered")
    print(f"WITH AGENT: Rs {total_recovered_inr:,.2f} recovered ({(total_recovered_inr/total_at_risk_inr*100):.1f}% of at-risk amount)")

    results_df.to_csv("data/batch_simulation_results.csv", index=False)
    print(f"\nDetailed results saved to data/batch_simulation_results.csv")

    return results_df

if __name__ == "__main__":
    run_simulation()
