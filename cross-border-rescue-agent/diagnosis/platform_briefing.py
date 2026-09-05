"""
platform_briefing.py
Uses Gemini to write a short, plain-English executive briefing
summarizing platform-wide payment health for Razorpay internal staff,
as clear bullet points instead of a paragraph.
"""

import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

def generate_platform_briefing(platform_data, rolling_risk, policy_accuracy):
    worsening = [c for c in rolling_risk["corridors"] if c["trend"] == "worsening"]
    improving = [c for c in rolling_risk["corridors"] if c["trend"] == "improving"]
    top_risk_merchant = platform_data["merchant_leaderboard"][0] if platform_data["merchant_leaderboard"] else None

    worsening_lines = "\n".join([
        f"  - {c['corridor']}: currently failing {c['recent_failure_rate_pct']}% of the time, up from a {c['baseline_failure_rate_pct']}% baseline"
        for c in worsening
    ]) or "  - none"

    improving_lines = "\n".join([
        f"  - {c['corridor']}: currently failing {c['recent_failure_rate_pct']}% of the time, down from a {c['baseline_failure_rate_pct']}% baseline"
        for c in improving
    ]) or "  - none"

    prompt = f"""You are a payments risk analyst writing a short executive briefing for Razorpay's internal risk operations team.

Write EXACTLY 4 bullet points, one sentence each, plain English, each starting with "- ". No other text, no headers, no intro sentence. Use the exact numbers given below - do not swap which number is "current" and which is "baseline".

Bullet 1: overall recovery performance (amount recovered, amount at risk, recovery rate).
Bullet 2: the single biggest current risk - either the worst worsening corridor or the highest-risk merchant, whichever is more severe. State the CURRENT failure rate and the baseline it moved from, correctly labeled.
Bullet 3: the biggest positive signal - the most improved corridor if any, otherwise the best-performing corridor overall. State the CURRENT failure rate and baseline correctly labeled.
Bullet 4: policy decision honesty - the automated recovery accuracy rate and the false-positive cost.

DATA:
- Total payments: {platform_data['total_payments']}
- Total amount at risk: Rs {platform_data['total_at_risk_inr']:,.0f}
- Total recovered: Rs {platform_data['total_recovered_inr']:,.0f}
- Recovery rate: {platform_data['recovery_rate_pct']}%

WORSENING CORRIDORS (current rate is HIGHER than baseline):
{worsening_lines}

IMPROVING CORRIDORS (current rate is LOWER than baseline):
{improving_lines}

TOP RISK MERCHANT: {top_risk_merchant['merchant_name'] if top_risk_merchant else 'N/A'}, Rs {top_risk_merchant['amount_at_risk_inr']:,.0f} at risk, {top_risk_merchant['failure_rate_pct']}% failure rate

POLICY ACCURACY: {policy_accuracy['proceed_accuracy_pct']}% of automated recovery decisions were correct, Rs {policy_accuracy['false_positive_cost_inr']:,.0f} false-positive cost
"""

    try:
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=prompt
        )
        return response.text.strip()
    except Exception:
        return (
            f"- Platform recovered Rs {platform_data['total_recovered_inr']:,.0f} of Rs {platform_data['total_at_risk_inr']:,.0f} at risk ({platform_data['recovery_rate_pct']}% recovery rate).\n"
            f"- Worsening corridors: {[c['corridor'] for c in worsening] if worsening else 'none'}.\n"
            f"- Improving corridors: {[c['corridor'] for c in improving] if improving else 'none'}.\n"
            f"- Policy accuracy: {policy_accuracy['proceed_accuracy_pct']}% (AI briefing temporarily unavailable, showing raw summary)."
        )
