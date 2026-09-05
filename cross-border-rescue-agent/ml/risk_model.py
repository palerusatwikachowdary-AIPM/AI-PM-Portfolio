"""
risk_model.py
Trains a machine learning model to predict whether a cross-border
payment is likely to FAIL, based on patterns in the synthetic data.
"""

import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score, classification_report
import joblib

def load_and_prepare_data(csv_path="data/synthetic_payments.csv"):
    df = pd.read_csv(csv_path)

    encoders = {}
    for column in ["corridor", "provider"]:
        encoder = LabelEncoder()
        df[column + "_encoded"] = encoder.fit_transform(df[column])
        encoders[column] = encoder

    df["target_will_fail"] = (df["status"] == "failed").astype(int)

    # Added two new explicit signal columns to help the model
    df["is_late_night"] = df["hour_of_day"].apply(lambda h: 1 if h >= 23 or h <= 4 else 0)
    df["is_large_amount"] = df["amount_inr"].apply(lambda a: 1 if a > 300000 else 0)

    feature_columns = [
        "corridor_encoded", "provider_encoded",
        "amount_inr", "hour_of_day",
        "is_late_night", "is_large_amount"
    ]

    X = df[feature_columns]
    y = df["target_will_fail"]

    return X, y, encoders, feature_columns

def train_model():
    print("Loading data...")
    X, y, encoders, feature_columns = load_and_prepare_data()

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    print("Training model...")
    # class_weight="balanced" tells the model: don't just guess the majority class,
    # pay equal attention to catching failures even though they're rarer
    model = RandomForestClassifier(
        n_estimators=200, random_state=42, class_weight="balanced", max_depth=8
    )
    model.fit(X_train, y_train)

    print("Evaluating model...")
    predictions = model.predict(X_test)
    accuracy = accuracy_score(y_test, predictions)

    print(f"\nModel accuracy: {accuracy:.2%}")
    print("\nDetailed report:")
    print(classification_report(y_test, predictions, target_names=["Success", "Failed"]))

    joblib.dump(model, "ml/risk_model.pkl")
    joblib.dump(encoders, "ml/encoders.pkl")
    joblib.dump(feature_columns, "ml/feature_columns.pkl")
    print("\nModel saved to ml/risk_model.pkl")

    return model, encoders, feature_columns

def predict_risk(model, encoders, feature_columns, corridor, provider, amount_inr, hour_of_day):
    corridor_encoded = encoders["corridor"].transform([corridor])[0]
    provider_encoded = encoders["provider"].transform([provider])[0]
    is_late_night = 1 if hour_of_day >= 23 or hour_of_day <= 4 else 0
    is_large_amount = 1 if amount_inr > 300000 else 0

    input_data = pd.DataFrame([{
        "corridor_encoded": corridor_encoded,
        "provider_encoded": provider_encoded,
        "amount_inr": amount_inr,
        "hour_of_day": hour_of_day,
        "is_late_night": is_late_night,
        "is_large_amount": is_large_amount
    }])[feature_columns]

    risk_probability = model.predict_proba(input_data)[0][1]
    return round(risk_probability * 100, 1)

if __name__ == "__main__":
    model, encoders, feature_columns = train_model()

    print("\n--- Example prediction: risky payment ---")
    risk = predict_risk(
        model, encoders, feature_columns,
        corridor="UAE -> India", provider="Local_Bank_Transfer",
        amount_inr=450000, hour_of_day=2
    )
    print(f"Predicted risk of failure: {risk}%")

    print("\n--- Example prediction: safe payment ---")
    risk2 = predict_risk(
        model, encoders, feature_columns,
        corridor="Germany -> India", provider="Visa",
        amount_inr=50000, hour_of_day=14
    )
    print(f"Predicted risk of failure: {risk2}%")
