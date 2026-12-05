"""Telegram regressions. External I/O is simulated."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from telegram.error import RetryAfter, TimedOut

from app.agents.evidence import Answer, verified_excerpts
from app.agents.intake import (
    Interpretation,
    catalogue_location,
    missing,
    rupee_amounts,
    update_requirements,
    validate_commercial_language,
)
from app.integrations.messaging import delivery, ingress, quote_attachment, telegram
from app.integrations.messaging.render import chunks
from app.observability import redact_contact


@pytest.fixture
def receiver(monkeypatch):
    fake = SimpleNamespace()
    fake.add_handler = lambda handler: setattr(fake, "callback", handler.callback)
    fake.run_polling = lambda **kwargs: None
    builder = SimpleNamespace(token=lambda _: SimpleNamespace(build=lambda: fake))
    monkeypatch.setattr(telegram, "Application", SimpleNamespace(builder=lambda: builder))
    monkeypatch.setattr(telegram, "configure", lambda: None)
    monkeypatch.setattr(
        telegram,
        "settings",
        lambda: SimpleNamespace(
            telegram_owner_user_id="1",
            telegram_owner_bot_token="fixture",
            telegram_customer_bot_token="fixture",
            deepgram_tts_enabled=False,
        ),
    )

    async def fake_send_reply(mid, sender, chat, text, send):
        for part in chunks(text):
            await send(part)

    monkeypatch.setattr(delivery, "send_reply", fake_send_reply)

    def act(text, *, account="customer", chat="private", sender=1):
        telegram.start(account)
        msg = SimpleNamespace(
            text=text,
            voice=None,
            chat=SimpleNamespace(type=chat, id=1),
            from_user=SimpleNamespace(id=sender),
            reply_text=AsyncMock(),
            reply_document=AsyncMock(),
        )
        asyncio.run(fake.callback(SimpleNamespace(effective_message=msg, update_id=1), None))
        return msg

    return act


def test_group_and_unlisted_owner_are_ignored(receiver):
    receiver("/start", chat="group").reply_text.assert_not_called()
    receiver("/start", account="owner", sender=2).reply_text.assert_not_called()


def test_start_does_not_enter_inference(receiver, monkeypatch):
    def unexpected(*_):
        pytest.fail("Welcome must not submit to inference")

    monkeypatch.setattr(ingress, "store", unexpected)
    assert "wedding demo" in receiver("/start").reply_text.call_args.args[0]


def test_missing_quotation_feedback(receiver, monkeypatch):
    def missing(*_):
        raise quote_attachment.QuoteUnavailable("Please request a current quotation first.")

    monkeypatch.setattr(quote_attachment, "attachment", missing)
    assert receiver("/quotation").reply_text.call_args.args[0].startswith("Please request")


def test_deep_link_keeps_welcome(receiver, monkeypatch):
    monkeypatch.setattr(ingress, "store", lambda *_: pytest.fail("Control entered inbox"))
    for command in ("/start demo", "/help", "/unknown", "/confirmvoice invalid", "/confirmbooking invalid", "   "):
        receiver(command).reply_text.assert_called()
    assert "Welcome" in receiver("/start demo").reply_text.call_args.args[0]


def test_reply_preserves_the_last_line(receiver, monkeypatch):
    monkeypatch.setattr(ingress, "store", lambda *_: "fixture")
    body = "తెలుగు 🌸 " * 810 + "Last line"
    monkeypatch.setattr(ingress, "process", lambda *_: {"text": body})
    result = receiver("Show details")
    parts = [c.args[0] for c in result.reply_text.call_args_list]
    assert "".join(parts) == body
    assert all(len(part.encode("utf-16-le")) // 2 <= 4000 for part in parts)


def test_lakh_is_normalized_before_persistence():
    parsed = Interpretation(intent="requirements", budget_paise=5000000)
    normalized = validate_commercial_language(parsed, "Maximum ₹5 lakh.", {})
    assert update_requirements({}, normalized)["budget_paise"] == 50000000


@pytest.mark.parametrize(
    ("input", "value"), [("5 lakhs", 50000000), ("₹4.85 lakh", 48500000), ("ఐదు లక్షల బడ్జెట్", 50000000)]
)
def test_money_examples(input, value):
    assert rupee_amounts(input) == {value}


def test_geography_and_venue_only_requirements():
    rows = [{"city": "Rajahmundry", "area": "Morampudi"}, {"city": "Rajahmundry", "area": "Bommuru"}]
    first = catalogue_location(
        Interpretation(intent="quote", city="Rajahmundry", areas=["Andhra"]),
        "Rajahmundry wedding with Andhra vegetarian food",
        {"areas": ["Andhra"]},
        rows,
    )
    assert first.city == "Rajahmundry" and first.areas == []
    selected = catalogue_location(Interpretation(intent="venues", city="Morampudi"), "near Morampudi", {}, rows)
    assert selected.city == "Rajahmundry" and selected.areas == ["Morampudi"]
    derived = catalogue_location(
        Interpretation(intent="requirements", city="Rajahmundry", areas=["Morampudi"]),
        "AC hall near Morampudi",
        {},
        rows,
    )
    assert derived.city == "Rajahmundry" and derived.areas == ["Morampudi"]
    assert missing({"event_date": "2027-02-14", "city": "Rajahmundry", "guest_count": 500}, "venues") == []


def test_alt_dates_take_priority_over_followup_and_explicit_quote_survives():
    assert (
        validate_commercial_language(
            Interpretation(intent="followup", followup_days=3), "Yes check", {"pending_dates": "alternatives"}
        ).intent
        == "venue_dates"
    )
    turn = validate_commercial_language(
        Interpretation(intent="requirements", budget_paise=5000000),
        "Maximum ₹5 lakh. Give me the complete package price.",
        {},
    )
    assert turn.intent == "quote" and turn.budget_paise == 50000000
    assert validate_commercial_language(turn, "Budget ₹5 lakh or ₹6 lakh", {}).intent == "clarify"


def test_source_evidence_and_privacy():
    evidence = [{"body": "This property has six guest rooms.", "title": "Test hall", "page": 1}]
    claim = Answer(claims=[{"passage": 1, "excerpt": "This property has six guest rooms."}])
    assert verified_excerpts(claim, evidence) == ["This property has six guest rooms. [Test hall, p. 1]"]
    mismatch = Answer(claims=[{"passage": 1, "excerpt": "This property has twelve guest rooms."}])
    assert verified_excerpts(mismatch, evidence) == []
    assert redact_contact("Email qa@example.invalid and budget ₹5 lakh") == "Email [email] and budget ₹5 lakh"


def test_acceptance_amount_is_normalized_without_a_requirement_edit():
    result = validate_commercial_language(
        Interpretation(intent="accept"), "We accept the ₹5 lakh package.", {"quote_version": 2}
    )
    assert result.intent == "accept" and result.offer_paise == 50000000 and result.budget_paise is None
    assert (
        validate_commercial_language(
            Interpretation(intent="accept", offer_paise=50000000),
            "We do not accept the ₹5 lakh quote.",
            {"quote_version": 2},
        ).intent
        == "clarify"
    )


@pytest.mark.parametrize(
    ("failure", "expected"), [(None, "sent"), (RetryAfter(2), "pending"), (TimedOut(), "uncertain")]
)
def test_reply_state_after_provider_outcome(monkeypatch, failure, expected):
    events = []

    def receipt(*_, **new):
        if not new:
            return {"delivery_attempts": 1}
        events.append(new)

    monkeypatch.setattr(delivery, "receipt", receipt)
    sender = AsyncMock(side_effect=failure)
    assert asyncio.run(delivery.send_reply("fixture", 1, 1, "Reply", sender)) == expected
    assert events[0]["state"] == expected
