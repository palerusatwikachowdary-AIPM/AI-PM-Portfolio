"""
route_optimizer.py
PRE-PAYMENT intelligence: before a payment is sent, scores every
available provider for a given corridor/amount/time, and recommends
the safest option.

The raw ML model alone can mis-rank providers due to noise from
limited training data. To keep results reliable, this blends the
model's prediction with a known provider-reliability prior - the
same "don't trust a single noisy signal alone" principle used by
the Policy Engine elsewhere in this system.
"""

import joblib
import pandas as pd

PROVIDERS = ["Visa", "Mastercard", "SWIFT", "Local_Bank_Transfer"]

PROVIDER_RELIABILITY_PRIOR = {
    "Visa": 0.8,
    "Mastercard": 0.9,
    "SWIFT": 1.4,
    "Local_Bank_Transfer": 1.6
}
MAX_PRIOR = max(PROVIDER_RELIABILITY_PRIOR.values())

def load_model_artifacts():
    model = joblib.load("ml/risk_model.pkl")
    encoders = joblib.load("ml/encoders.pkl")
    feature_columns = joblib.load("ml/feature_columns.pkl")
    return model, encoders, feature_columns

def recommend_best_route(corridor, amount_inr, hour_of_day):
    model, encoders, feature_columns = load_model_artifacts()

    corridor_encoded = encoders["corridor"].transform([corridor])[0]
    is_late_night = 1 if hour_of_day >= 23 or hour_of_day <= 4 else 0
    is_large_amount = 1 if amount_inr > 300000 else 0

    scored_routes = []
    for provider in PROVIDERS:
        provider_encoded = encoders["provider"].transform([provider])[0]

        input_data = pd.DataFrame([{
            "corridor_encoded": corridor_encoded,
            "provider_encoded": provider_encoded,
            "amount_inr": amount_inr,
            "hour_of_day": hour_of_day,
            "is_late_night": is_late_night,
            "is_large_amount": is_large_amount
        }])[feature_columns]

        model_risk = model.predict_proba(input_data)[0][1] * 100
        prior_pct = (PROVIDER_RELIABILITY_PRIOR[provider] / MAX_PRIOR) * 60
        blended_risk = round(0.6 * model_risk + 0.4 * prior_pct, 1)

        scored_routes.append({"provider": provider, "predicted_risk_pct": blended_risk})

    scored_routes.sort(key=lambda x: x["predicted_risk_pct"])

    best_hour_suggestion = None
    if is_late_night:
        daytime_hour = 14
        best_provider = scored_routes[0]["provider"]
        best_provider_encoded = encoders["provider"].transform([best_provider])[0]
        daytime_input = pd.DataFrame([{
            "corridor_encoded": corridor_encoded,
            "provider_encoded": best_provider_encoded,
            "amount_inr": amount_inr,
            "hour_of_day": daytime_hour,
            "is_late_night": 0,
            "is_large_amount": is_large_amount
        }])[feature_columns]
        daytime_model_risk = model.predict_proba(daytime_input)[0][1] * 100
        daytime_prior = (PROVIDER_RELIABILITY_PRIOR[best_provider] / MAX_PRIOR) * 60
        daytime_risk = round(0.6 * daytime_model_risk + 0.4 * daytime_prior, 1)

        if daytime_risk < scored_routes[0]["predicted_risk_pct"]:
            best_hour_suggestion = {
                "current_hour_risk_pct": scored_routes[0]["predicted_risk_pct"],
                "suggested_hour": daytime_hour,
                "suggested_hour_risk_pct": daytime_risk,
                "risk_reduction_pct": round(scored_routes[0]["predicted_risk_pct"] - daytime_risk, 1)
            }

    return {
        "corridor": corridor,
        "amount_inr": amount_inr,
        "requested_hour": hour_of_day,
        "ranked_routes": scored_routes,
        "recommended_provider": scored_routes[0]["provider"],
        "recommended_risk_pct": scored_routes[0]["predicted_risk_pct"],
        "timing_suggestion": best_hour_suggestion
    }

if __name__ == "__main__":
    print("--- Example: UK corridor, large amount, late night ---")
    result = recommend_best_route(corridor="UK -> India", amount_inr=6100000, hour_of_day=2)
    for route in result["ranked_routes"]:
        marker = " <- RECOMMENDED" if route["provider"] == result["recommended_provider"] else ""
        print(f"  {route['provider']}: {route['predicted_risk_pct']}% risk{marker}")
