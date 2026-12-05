"""Exercise Telegram routing against hosted SQL with synthetic inputs and no provider sends."""

import sys
from uuid import uuid4

from env_support import ROOT

sys.path.insert(0, str(ROOT / "backend"))
from app.agents.intake import Interpretation
from app.config import settings
from app.database import customer_context, transaction
from app.workflows.sales_graph import handle


def run():
    settings().business_code = "GODAVARI_EVENTS_ACCEPTANCE"
    identity = "qa-" + uuid4().hex
    with transaction() as db, db.transaction(force_rollback=True):
        ctx = customer_context(db, "telegram", "customer", identity, identity)

        def say(index, text, **fields):
            def parsed(*_):
                if text.startswith("/confirmbooking"):
                    raise AssertionError("A protected confirmation reached inference")
                return Interpretation(**fields)

            return handle(
                db,
                ctx,
                "telegram",
                "customer",
                identity,
                f"{identity}-{index}",
                text,
                parsed,
            )

        base = dict(city="Rajahmundry", guest_count=500, ac=True)
        first = say(
            1,
            "Rajahmundry AC halls for 500 guests on 14 February 2027",
            intent="venues",
            event_date="2027-02-14",
            **base,
        )
        assert (
            "Morampudi Convention Hall" in first["text"]
            and "Bommuru Grand Hall" in first["text"]
        )
        bad_date = say(
            2,
            "Rajahmundry halls for 500 guests on 20 January 2027",
            intent="venues",
            event_date="2027-01-20",
            **base,
        )
        assert bad_date["pending_dates"] == "alternatives"
        asked = say(3, "Yes check", intent="followup", followup_days=3)
        assert asked["pending_dates"] == "window" and "date range" in asked["text"]
        found = say(
            4,
            "Check between 2027-02-13 and 2027-02-15",
            intent="venue_dates",
            date_from="2027-02-13",
            date_to="2027-02-15",
        )
        assert (
            "14 February 2027" in found["text"]
            and "Morampudi Convention Hall" in found["text"]
        )
        assert not db.execute(
            "select 1 from followups where business_id=%s and customer_id=%s",
            (ctx.business, ctx.customer),
        ).fetchone()
        quote = say(
            5,
            "Rajahmundry 14 February 2027, 500 guests, maximum ₹5 lakh, AC hall, Andhra vegetarian catering, decoration and photography. Give me the complete package price.",
            intent="requirements",
            event_date="2027-02-14",
            areas=["Andhra"],
            budget_paise=5000000,
            services=["venue", "catering", "decoration", "photography"],
            **base,
        )
        assert quote["quote"]["selling_paise"] == 45000000, quote
        say(51,"Which function halls are available?",intent="venues",services=["venue"])
        totals=db.execute("select details from wedding_requirements where business_id=%s and customer_id=%s order by version desc limit 1",(ctx.business,ctx.customer)).fetchone()["details"]
        assert set(totals["services"])=={"venue","catering","decoration","photography"}
        stage = say(
            6, "We accept the ₹4.50 lakh quote.", intent="accept", offer_paise=45000000
        )
        proof = stage["booking_confirmation"]
        assert proof["quote"] == quote["quote"]["id"] and proof["amount"] == 45000000
        assert not db.execute(
            "select 1 from bookings where business_id=%s and customer_id=%s and purpose='wedding'",
            (ctx.business, ctx.customer),
        ).fetchone()
        denied = say(7, "/confirmbooking " + "0" * 32)
        assert "unavailable" in denied["text"]
        assert "saved" in say(8, "/confirmbooking " + proof["token"])["text"]
        assert "pending approval" in say(9, "/confirmbooking " + proof["token"])["text"]
        assert (
            db.execute(
                "select count(*) n from bookings where business_id=%s and customer_id=%s and purpose='wedding'",
                (ctx.business, ctx.customer),
            ).fetchone()["n"]
            == 1
        )
    print(
        "PASS: Telegram-shaped venue-only search, alternate dates, corrected budget, quote and scoped confirmation with replay."
    )


if __name__ == "__main__":
    run()
