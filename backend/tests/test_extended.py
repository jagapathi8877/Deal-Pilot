import json

import httpx
import pytest

from app.agents.intake import Interpretation, validate_commercial_language
from app.business_logic.pricing_engine import automatic_floor, minimum_price
from app.integrations.messaging.meta_adapter import send
from app.integrations.messaging.waha_transport import send_text
from app.integrations.razorpay_test import create_test_link
from app.workflows.owner import RECOVERY


@pytest.mark.parametrize("guests", range(100, 801, 50))
def test_profit_floor(guests):
    cost = 10000000 + guests * 30000 + 4500000 + 3500000 + 2000000
    floor = minimum_price(cost, 1500)
    assert (floor - cost) * 10000 >= floor * 1500
    assert (floor - 1 - cost) * 10000 < (floor - 1) * 1500
    assert automatic_floor(cost, 45000000, 1500, 500) >= floor


def test_counteroffer_does_not_change_budget():
    parsed = Interpretation(intent="simplify", budget_paise=48500000)
    result = validate_commercial_language(parsed, "Could you offer ₹4.85 lakh?", {"quote_version": 2})
    assert result.intent == "offer" and result.offer_paise == 48500000 and result.budget_paise is None


def test_external_contracts_offline():
    seen = []

    def handle(request):
        seen.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"id": "offline_fixture"})

    with httpx.Client(transport=httpx.MockTransport(handle)) as c:
        assert create_test_link(c, "rzp_test_fixture", "fake", 10000, "ref", 2, "demo")["id"] == "offline_fixture"
        assert seen[0][1]["notify"] == {"sms": False, "email": False}
        with pytest.raises(ValueError):
            create_test_link(c, "rzp_live_fixture", "fake", 10000, "ref", 2, "demo")
        assert send_text(c, "https://offline.invalid", "key", "default", "1@c.us", "demo")["id"] == "offline_fixture"
    assert seen[1][0] == "/api/sendText"
    with pytest.raises(NotImplementedError):
        send()
    assert len(RECOVERY) == 4
