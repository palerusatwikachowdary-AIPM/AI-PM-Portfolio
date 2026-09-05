"""
live_demo.py
The ONE piece of this project that touches Razorpay's REAL test-mode API.
Creates a real test Order, then uses Razorpay's published test card
details to simulate a real payment attempt (success or decline).
"""

import os
from dotenv import load_dotenv
import razorpay

load_dotenv()

client = razorpay.Client(auth=(
    os.getenv("RAZORPAY_KEY_ID"),
    os.getenv("RAZORPAY_KEY_SECRET")
))

def create_test_order(amount_inr, currency="INR"):
    """Creates a real test-mode Order on Razorpay's sandbox."""
    order_data = {
        "amount": int(amount_inr * 100),  # Razorpay uses paise, not rupees
        "currency": currency,
        "payment_capture": 1
    }
    order = client.order.create(data=order_data)
    return order

if __name__ == "__main__":
    print("Creating a real test-mode order on Razorpay's sandbox...\n")
    order = create_test_order(amount_inr=5000)

    print("Order created successfully!")
    print(f"Order ID: {order['id']}")
    print(f"Amount: {order['amount'] / 100} {order['currency']}")
    print(f"Status: {order['status']}")
    print("\nFull order details:")
    print(order)
