import hashlib
import hmac
import json


def normalize(raw, signature, secret, algorithm="sha512"):
    if (
        algorithm != "sha512"
        or not secret
        or not hmac.compare_digest(hmac.new(secret.encode(), raw, hashlib.sha512).hexdigest(), signature)
    ):
        raise ValueError("Invalid WAHA signature")
    obj = json.loads(raw)
    if obj.get("event") != "message" or obj.get("session") != "default":
        return None
    p = obj["payload"]
    if p.get("fromMe") or not p["from"].endswith("@c.us"):
        return None
    result = {"event": p["id"], "sender": p["from"], "chat": p["from"], "text": p.get("body") or ""}
    if p.get("hasMedia") or p.get("media"):
        from app.integrations.messaging.waha_media import metadata

        result["media"] = metadata(p.get("media") or {})
    return result
