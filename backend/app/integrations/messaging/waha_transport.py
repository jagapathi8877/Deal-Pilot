"""REST implementation for a later paired WAHA session. No running service activates this transport."""


def send_text(client, base_url, api_key, session, chat, text):
    r = client.post(
        base_url.rstrip("/") + "/api/sendText",
        headers={"X-Api-Key": api_key},
        json={"session": session, "chatId": chat, "text": text},
        timeout=15,
    )
    r.raise_for_status()
    return r.json()
