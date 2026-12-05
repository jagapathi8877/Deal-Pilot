"""Only user access tokens are used by the private quotation archive."""

from uuid import UUID

import httpx

from app.config import settings


def archive(ctx, quote_id, content, token):
    if ctx.role not in ("owner", "staff"):
        raise PermissionError("Staff required")
    cfg = settings()
    key = f"dealpilot-wedding-quotations/{ctx.business}/{UUID(str(quote_id))}.pdf"
    root = cfg.supabase_url.rstrip("/") + "/storage/v1/"
    auth = {"Authorization": "Bearer " + token, "apikey": cfg.supabase_publishable_key}
    with httpx.Client(timeout=20) as client:
        res = client.post(
            root + "object/" + key,
            content=content,
            headers={**auth, "Content-Type": "application/pdf", "x-upsert": "false"},
        )
        if res.status_code not in (200, 201) and res.json().get("error") != "Duplicate":
            res.raise_for_status()
        signed = client.post(root + "object/sign/" + key, json={"expiresIn": 300}, headers=auth)
        signed.raise_for_status()
        return root.rstrip("/") + signed.json()["signedURL"]
