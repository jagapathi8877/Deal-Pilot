import httpx

from app.config import settings


def routes():
    cfg = settings()
    with httpx.Client(timeout=10) as client:
        r = client.get("https://api.groq.com/openai/v1/models", headers={"Authorization": "Bearer " + cfg.groq_api_key})
        r.raise_for_status()
        ids = {m["id"] for m in r.json()["data"]}
        return {
            name: model in ids
            for name, model in {
                "primary": cfg.groq_primary_model,
                "reasoning": cfg.groq_reasoning_model,
                "light": cfg.groq_light_model,
            }.items()
        }
