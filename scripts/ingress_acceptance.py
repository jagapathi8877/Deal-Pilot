"""Local signed WAHA delivery through durable SQL ingestion; no WhatsApp network connection."""

import sys, json, hmac, hashlib
from uuid import uuid4
from env_support import ROOT

sys.path.insert(0, str(ROOT / "backend"))
from app.config import settings
from app.integrations.messaging.ingress import accept_waha, process
from app.agents.intake import Interpretation

settings().business_code = "GODAVARI_EVENTS_ACCEPTANCE"
ref = str(uuid4())
raw = json.dumps(
    {
        "event": "message",
        "session": "default",
        "payload": {
            "fromMe": False,
            "id": ref,
            "from": "synthetic-" + ref + "@c.us",
            "body": "Would like a wedding for 500 guests",
        },
    }
).encode()
signature = hmac.new(b"offline", raw, hashlib.sha512).hexdigest()
mid = accept_waha(raw, signature, "offline", "sha512")
assert mid == accept_waha(raw, signature, "offline", "sha512")
parse = lambda *_: Interpretation(intent="requirements", guest_count=500)
first = process(mid, parse)
assert "wedding date" in first["text"]
assert (
    process(
        mid, lambda *_: (_ for _ in ()).throw(AssertionError("duplicate inference"))
    )
    == first
)
print(
    "PASS: HMAC, durable receipt before inference, customer question and idempotent duplicate."
)
from unittest.mock import patch


def signed_control(event, body, media=None):
    payload = {
        "fromMe": False,
        "id": event,
        "from": "synthetic-" + ref + "@c.us",
        "body": body,
    }
    if media:
        payload.update(hasMedia=True, media=media)
    content = json.dumps(
        {"event": "message", "session": "default", "payload": payload}
    ).encode()
    return accept_waha(
        content,
        hmac.new(b"offline", content, hashlib.sha512).hexdigest(),
        "offline",
        "sha512",
    )


voice = ref + "-voice"
with (
    patch("app.integrations.messaging.waha_media.fetch", return_value=b"fixture"),
    patch(
        "app.integrations.messaging.waha_media.transcript", return_value="500 guests"
    ),
):
    note = signed_control(
        voice, "", {"url": "/api/files/default/note.ogg", "mimetype": "audio/ogg"}
    )
    assert "/confirmvoice" in process(note, parse)["text"]
    image = signed_control(
        ref + "-image",
        "",
        {"url": "/api/files/default/ref.png", "mimetype": "image/png"},
    )
    assert "attachment" in process(image, parse)["text"]
assert (
    "wedding date"
    in process(signed_control(ref + "-confirm", "/confirmvoice " + voice), parse)[
        "text"
    ]
)
assert (
    "current quotation"
    in process(signed_control(ref + "-quote", "/quotation"), parse)["text"]
)
print(
    "PASS: signed image and voice receipts, transcript confirmation and missing quotation through the durable worker path."
)
