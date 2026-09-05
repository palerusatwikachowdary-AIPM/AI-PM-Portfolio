"""
add_merchants.py
Assigns each synthetic payment to one of several simulated merchants,
so we can build a Razorpay-internal PLATFORM view (patterns across
many businesses) alongside the existing single-merchant view.
"""

import pandas as pd
import random

random.seed(42)

MERCHANTS = [
    {"id": "MER_001", "name": "Meridian Exports"},
    {"id": "MER_002", "name": "Northwind Textiles"},
    {"id": "MER_003", "name": "Bluepeak Freelance Hub"},
    {"id": "MER_004", "name": "Sundar Agro Traders"},
    {"id": "MER_005", "name": "Coastal Software Services"}
]

def assign_merchants(csv_path="data/synthetic_payments.csv"):
    df = pd.read_csv(csv_path)

    if "merchant_id" in df.columns:
        print("Merchants already assigned. Skipping.")
        print(df["merchant_id"].value_counts())
        return

    merchant_ids = [m["id"] for m in MERCHANTS]
    df["merchant_id"] = [random.choice(merchant_ids) for _ in range(len(df))]

    merchant_lookup = {m["id"]: m["name"] for m in MERCHANTS}
    df["merchant_name"] = df["merchant_id"].map(merchant_lookup)

    df.to_csv(csv_path, index=False)
    print(f"Assigned {len(MERCHANTS)} merchants across {len(df)} payments.")
    print("\nPayments per merchant:")
    print(df["merchant_id"].value_counts())

if __name__ == "__main__":
    assign_merchants()
