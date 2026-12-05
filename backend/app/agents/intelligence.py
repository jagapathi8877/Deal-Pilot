from typing import Literal

from langchain_groq import ChatGroq
from pydantic import BaseModel

from app.business_logic.pricing_engine import inr
from app.config import settings
from app.workflows.operations_graph import run


class Review(BaseModel):
    sections: list[
        Literal["overview", "opportunities", "profitability", "vendors", "approvals", "calendar", "incidents"]
    ]
    language: Literal["en", "te"] = "en"


def review(db, ctx, text):
    cfg = settings()
    model = ChatGroq(
        api_key=cfg.groq_api_key, model=cfg.groq_light_model, max_tokens=360, temperature=0, timeout=20, max_retries=0
    )
    message = model.bind(response_format={"type": "json_object"}).invoke(
        [
            (
                "system",
                "Choose read-only owner report sections for this Telugu/English question. Return JSON with sections and language. language must be exactly te or en. Allowed sections: overview, opportunities, profitability, vendors, approvals, calendar, incidents. Use profitability for per-wedding contribution, opportunities for unconfirmed customers.",
            ),
            ("user", text),
        ]
    )
    import json

    fields = json.loads(message.content)
    fields["language"] = {"Telugu": "te", "English": "en", "telugu": "te", "english": "en"}.get(
        fields.get("language"), fields.get("language", "en")
    )
    plan = Review.model_validate(fields)
    blocks = []
    for name in dict.fromkeys(plan.sections[:5]):
        data = run(db, ctx, "report", module=name)
        if name == "overview":
            if plan.language == "te":
                blocks.append(
                    f"ఈ నెలలో ధృవీకరించిన బుకింగ్‌లు {data['confirmed']}. ఒప్పందాల విలువ {inr(data['revenue_paise'])}. అంచనా కాంట్రిబ్యూషన్ {inr(data['contribution_paise'])}."
                )
            else:
                blocks.append(
                    f"This month: {data['confirmed']} confirmed bookings, {inr(data['revenue_paise'])} contracted value, {inr(data['contribution_paise'])} estimated contribution."
                )
        else:
            blocks.append(name.capitalize() + ": " + str(len(data)))
            for record in data[:8]:
                blocks.append(
                    " · ".join(f"{k} {inr(int(v)) if k.endswith('_paise') else v}" for k, v in record.items())
                )
    return "\n".join(blocks) or "Please specify a booking or reporting question."
