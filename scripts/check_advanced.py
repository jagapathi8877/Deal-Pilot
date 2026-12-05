import sys
from uuid import uuid4
from env_support import ROOT, settings

sys.path.insert(0, str(ROOT / "backend"))
from app.database import transaction, customer_context, staff_context
from app.integrations.messaging.telegram import owner_reply
from app.agents.vendor import compare
from app.rag.retriever import retrieve
from app.agents.intake import Interpretation
from app.workflows.sales_graph import handle
from app.workflows.quotations import latest_quote, fresh
from app.workflows.owner import approval
import json


class Rollback(Exception):
    pass


env = settings()
runid = str(uuid4())
try:
    with transaction() as db:
        ctx = customer_context(db, "replay", "exceptions", runid, runid)

        def say(n, text, **fields):
            return handle(
                db,
                ctx,
                "replay",
                "exceptions",
                runid,
                runid + str(n),
                text,
                lambda *_: Interpretation(**fields),
            )

        doc = retrieve(db, ctx, "మోరంపూడి హాల్లో బయట క్యాటరింగ్ అనుమతిస్తారా? గదులు ఎన్ని?")
        assert doc and "six guest rooms" in doc[0]["body"]
        print(
            "Telugu retrieval score",
            round(doc[0]["score"], 4),
            "source page",
            doc[0]["page"],
        )
        r = say(
            0,
            "AC wedding hall and all services for 500 guests, ₹5 lakh near Morampudi",
            intent="requirements",
            city="Rajahmundry",
            areas=["Morampudi"],
            ac=True,
            budget_paise=50000000,
            guest_count=500,
            services=["venue", "catering", "decoration", "photography"],
        )
        assert "wedding date" in r["text"]
        say(1, "14 February 2027", intent="requirements", event_date="2027-02-14")
        say(2, "Please quote", intent="quote")
        q = latest_quote(db, ctx)
        assert fresh(db, ctx, q)
        assert (
            "scheduled"
            in say(
                3, "Please check with us in a week", intent="followup", followup_days=7
            )["text"]
        )
        assert "cancelled" in say(4, "Stop follow-ups", intent="opt_out")["text"]
        assert (
            db.execute(
                "select state from followups where business_id=%s and customer_id=%s",
                (ctx.business, ctx.customer),
            ).fetchone()["state"]
            == "cancelled"
        )
        assert "visit" in say(5, "Arrange a visit", intent="visit")
        assert (
            "confirmed"
            in say(6, "Confirm the proposed visit", intent="confirm_visit")["text"]
        )
        say(7, "Please offer four lakh", intent="offer", offer_paise=40000000)
        action = db.execute(
            "select id from action_requests where business_id=%s and customer_id=%s",
            (ctx.business, ctx.customer),
        ).fetchone()["id"]
        say(8, "Correction: 700 guests", intent="requirements", guest_count=700)
        assert not fresh(db, ctx, q)
        uid = db.execute(
            "select dealpilot_gateway.owner_subject(%s,%s,%s) id",
            (
                "GODAVARI_EVENTS",
                env["TELEGRAM_OWNER_USER_ID"],
                env["TELEGRAM_OWNER_CHAT_ID"],
            ),
        ).fetchone()["id"]
        own = staff_context(db, uid)
        assert approval(db, own, action, "approved") == "stale"
        choices = compare(db, own, "decoration", "2027-02-14")
        assert [r["amount_paise"] for r in choices] == [3500000, 4000000]
        print(
            "Vendor comparison, missing date, consent withdrawal, confirmed visit and stale approval passed."
        )
        print(
            "Owner report:",
            ascii(
                owner_reply(
                    db,
                    env["TELEGRAM_OWNER_USER_ID"],
                    env["TELEGRAM_OWNER_CHAT_ID"],
                    "ఈ నెలలో ఎన్ని పెళ్లి బుకింగ్స్ వచ్చాయి? ఇంకా కన్ఫర్మ్ అవ్వని కస్టమర్లు ఎవరు? మనకు ఏ పెళ్లిలో ఎంత లాభం వస్తోంది?",
                )
            )[:500],
        )
        raise Rollback
except Rollback:
    pass
