"""
llm_diagnose.py
Uses Google Gemini to explain WHY a payment looks anomalous, in plain
English, based on structured signals from the risk model and anomaly
engine. States a secondary alternative hypothesis with a lower
confidence AND why it's less likely, so the confidence numbers have
a reproducible basis. If Gemini is temporarily unavailable, falls
back to a structured message built from the same evidence, so a
transient outage never breaks the payment check.
"""

import os
import sys
from dotenv import load_dotenv
from google import genai
from google.genai.errors import ServerError, ClientError, APIError

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "ml"))

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

def _fallback_diagnosis(corridor, provider, risk_score, anomaly_result):
    return f"""LIKELY CAUSE: {provider} processing delay on {corridor} (AI diagnosis temporarily unavailable, showing evidence-based summary)
CONFIDENCE: N/A - Gemini is temporarily unavailable
EVIDENCE:
- Actual processing time reached {anomaly_result['actual_minutes']} minutes, a {anomaly_result['deviation_pct']}% deviation from the corridor median of {anomaly_result['corridor_median_minutes']} minutes
- ML risk score: {risk_score}%, anomaly severity: {anomaly_result['severity']}, corridor historical failure rate: {anomaly_result['corridor_failure_rate']}%
ALTERNATIVE HYPOTHESIS: Not available while Gemini is unreachable
ALTERNATIVE CONFIDENCE: N/A
WHY LESS LIKELY: N/A
RECOMMENDED ACTION CATEGORY: retry_alternative_path"""


def diagnose_payment(payment_id, corridor, provider, risk_score, anomaly_result):
    prompt = f"""You are a payment operations analyst. Analyze this cross-border payment signal and explain the likely cause of the issue in plain English.

PAYMENT SIGNALS:
- Payment ID: {payment_id}
- Corridor: {corridor}
- Provider: {provider}
- ML Risk Score: {risk_score}% chance of failure
- Anomaly Status: {anomaly_result['severity']}
- Actual processing time: {anomaly_result['actual_minutes']} minutes
- Corridor normal (median) time: {anomaly_result['corridor_median_minutes']} minutes
- Corridor P90 time: {anomaly_result['corridor_p90_minutes']} minutes
- Deviation from normal: {anomaly_result['deviation_pct']}%
- This corridor's historical failure rate: {anomaly_result['corridor_failure_rate']}%

Respond in this exact format:
LIKELY CAUSE: [one short phrase, e.g. "Provider latency anomaly" or "Bank availability issue"]
CONFIDENCE: [a percentage, e.g. 85%]
EVIDENCE:
- [evidence point 1, referencing the actual numbers above]
- [evidence point 2]
ALTERNATIVE HYPOTHESIS: [a plausible second cause, different from the primary one]
ALTERNATIVE CONFIDENCE: [a lower percentage than the primary, e.g. 15%]
WHY LESS LIKELY: [one sentence citing evidence for why the primary cause is more likely than this alternative - must reference the actual numbers above, not just assert it]
RECOMMENDED ACTION CATEGORY: [one of: retry_same_provider, retry_alternative_path, escalate_to_ops, no_action_needed]
"""

    try:
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=prompt
        )
        return response.text
    except (ServerError, ClientError, APIError, Exception):
        return _fallback_diagnosis(corridor, provider, risk_score, anomaly_result)

if __name__ == "__main__":
    from anomaly_engine import compute_corridor_baselines, check_anomaly

    baselines = compute_corridor_baselines()
    anomaly_result = check_anomaly("UAE -> India", actual_duration_minutes=150, baselines=baselines)

    print("Asking Gemini to diagnose this payment...\n")
    diagnosis = diagnose_payment(
        payment_id="RP_92831",
        corridor="UAE -> India",
        provider="Local_Bank_Transfer",
        risk_score=78.5,
        anomaly_result=anomaly_result
    )

    print(diagnosis)
