import hashlib
import hmac
import json
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from googleapiclient.errors import HttpError

from app.documents.quotation import html
from app.integrations.calendar import sync
from app.integrations.messaging.waha_adapter import normalize
from app.integrations.payments import captured
from app.main import app


def test_gates():
    c = TestClient(app)
    assert c.get("/api/desk/profitability").status_code == 401
    assert c.post("/webhooks/waha").status_code == 503 and c.post("/webhooks/razorpay").status_code == 503


def test_waha():
    def event(me):
        raw = json.dumps(
            {
                "event": "message",
                "session": "default",
                "payload": {"fromMe": me, "id": "a", "from": "1@c.us", "body": "hello"},
            }
        ).encode()
        return raw, hmac.new(b"fixture", raw, hashlib.sha512).hexdigest()

    assert normalize(*event(False), "fixture")["event"] == "a"
    assert normalize(*event(True), "fixture") is None
    with pytest.raises(ValueError):
        normalize(b"{}", "bad", "fixture")


def test_payment():
    payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_demo",
                    "order_id": "order_demo",
                    "amount": 10000,
                    "currency": "INR",
                    "status": "captured",
                }
            }
        },
    }
    raw = json.dumps(payload).encode()
    sig = hmac.new(b"fixture", raw, hashlib.sha256).hexdigest()
    assert captured(raw, sig, "fixture", "order_demo", 10000) == "pay_demo"
    for args in [
        (raw + b" ", sig, "fixture", "order_demo", 10000),
        (raw, sig, "fixture", "other", 10000),
        (raw, sig, "fixture", "order_demo", 999),
    ]:
        with pytest.raises(ValueError):
            captured(*args)


def test_calendar():
    class Events:
        def __init__(self):
            self.writes = {}

        def events(self):
            return self

        def insert(self, calendarId, body):
            if body["id"] in self.writes:

                class Res(dict):
                    status = 409
                    reason = "exists"

                raise HttpError(Res(), b"{}")
            self.writes[body["id"]] = body
            return self

        def update(self, calendarId, eventId, body):
            assert eventId == body["id"]
            self.writes[eventId] = body
            return self

        def execute(self):
            return next(iter(self.writes.values()))

    e = Events()
    b = {"id": uuid4(), "starts_at": datetime.now(UTC), "ends_at": datetime.now(UTC), "status": "confirmed"}
    assert sync(e, "demo", b) == sync(e, "demo", b) and len(e.writes) == 1


def test_customer_quotation():
    q = {
        "public_snapshot": {
            "synthetic": True,
            "guests": 500,
            "venue": "Morampudi Convention Hall",
            "selling_paise": 45000000,
            "services": ["<script>"],
            "terms": {},
        },
        "version": 1,
        "valid_until": "2027-02-10",
    }
    output = html(q)
    assert "₹4,50,000" in output and "₹1,30,000" in output and "3,50,000" not in output and "<script>" not in output
