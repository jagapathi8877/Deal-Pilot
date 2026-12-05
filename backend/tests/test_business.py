from decimal import Decimal

import pytest

from app.agents.intake import Interpretation, lead_score, missing, update_requirements
from app.business_logic.pricing_engine import automatic_floor, margin_pct, minimum_price, optimize, whole_rupee_floor


def test_pdf_worked_examples():
    assert minimum_price(35000000, 1500) == 41176471
    assert whole_rupee_floor(minimum_price(43500000, 1500)) == 511765
    assert automatic_floor(35000000, 45000000, 1500, 500) == 42750000
    assert margin_pct(35000000, 45000000) == Decimal("22.22")
    assert margin_pct(35000000, 40000000) == Decimal("12.50")
    assert margin_pct(42500000, 48500000) == Decimal("12.37")
    assert minimum_price(42500000, 1500) == 50000000
    assert round(Decimal(174945 - 62500) / 174945 * 100, 2) == Decimal("64.27")
    assert 30 * 1499 + 20 * 3999 + 5 * 9999 == 174945


def test_intake():
    req = {"budget_paise": 50000000, "services": ["venue"], "guest_count": 500, "city": "Rajahmundry"}
    assert missing(req) == ["event_date"]
    req = update_requirements(req, Interpretation(intent="requirements", event_date="2027-02-14", guest_count=700))
    assert req["guest_count"] == 700 and req["budget_paise"] == 50000000 and lead_score(req, "quote") == 90
    with pytest.raises(ValueError):
        Interpretation(intent="requirements", guest_count=-1)
    with pytest.raises(ValueError):
        Interpretation(intent="requirements", business_id="other")


def test_large_catalogue():
    groups = [[{"cost_paise": j + 100, "per_guest": False} for j in range(6)] for _ in range(4)]
    assert optimize(groups, 500, 50)[0] == 900
