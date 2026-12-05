from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from googleapiclient.errors import HttpError

from app.integrations.calendar import remove
from app.integrations.messaging.waha_media import fetch, metadata, send_file


def test_private_media_download_and_delivery(monkeypatch):
    cfg = SimpleNamespace(waha_base_url="http://paired-test.invalid", waha_api_key="fixture")
    monkeypatch.setattr("app.integrations.messaging.waha_media.settings", lambda: cfg)
    seen = []

    def respond(request):
        seen.append(request.url.path)
        assert request.url.host == "paired-test.invalid"
        if request.method == "GET":
            return httpx.Response(200, content=b"%PDF-fixture", headers={"content-type": "application/pdf"})
        return httpx.Response(200, json={"id": "test"})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        ref = metadata({"url": "http://untrusted.invalid/api/files/default/hall.pdf", "mimetype": "application/pdf"})
        assert fetch(client, ref) == b"%PDF-fixture"
        for kind, filename in (
            ("application/pdf", "hall.pdf"),
            ("image/png", "reference.png"),
            ("audio/ogg", "voice.ogg"),
        ):
            assert send_file(client, cfg, "private", b"fixture", filename, kind) == {"id": "test"}
    assert seen == ["/api/files/default/hall.pdf", "/api/sendFile", "/api/sendImage", "/api/sendVoice"]
    for path in ("/../file.pdf", "/api/files/%2f../file.pdf", "/admin/private.pdf"):
        with pytest.raises(ValueError):
            metadata({"url": path, "mimetype": "application/pdf"})


def test_calendar_cancellation_can_be_retried():
    calls = []

    class Missing(dict):
        status = 410
        reason = "gone"

    class Calendar:
        def events(self):
            return self

        def delete(self, calendarId, eventId):
            calls.append(eventId)
            return self

        def execute(self):
            if len(calls) > 1:
                raise HttpError(Missing(), b"{}")

    b = {"id": uuid4(), "status": "cancelled"}
    api = Calendar()
    assert remove(api, "offline", b) == remove(api, "offline", b)
    assert calls == [b["id"].hex] * 2
    with pytest.raises(ValueError):
        remove(api, "offline", dict(b, status="pending_approval"))
