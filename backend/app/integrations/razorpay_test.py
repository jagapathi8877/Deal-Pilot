"""Razorpay Test Mode transport. Entry points remain disconnected in the application."""

from app.integrations.payments import captured


def create_test_link(client, key_id, secret, amount, booking, quote_version, business):
    if not key_id.startswith("rzp_test_") or not secret or amount <= 0:
        raise ValueError("Test credentials and positive integer paise required")
    payload = {
        "amount": amount,
        "currency": "INR",
        "description": "TEST PAYMENT · wedding advance",
        "reference_id": str(booking),
        "notify": {"sms": False, "email": False},
        "notes": {"business": str(business), "booking": str(booking), "quote_version": str(quote_version)},
    }
    response = client.post("https://api.razorpay.com/v1/payment_links", auth=(key_id, secret), json=payload, timeout=15)
    response.raise_for_status()
    return response.json()


def verify(raw, signature, webhook_secret, expected_order, expected_amount):
    return captured(raw, signature, webhook_secret, expected_order, expected_amount)
