"""Small held-out Section 17 evaluation using only fictional PDF facts. All business writes roll back."""

import json
import sys
from math import ceil
from statistics import median
from time import monotonic, sleep
from uuid import uuid4

from env_support import ROOT

sys.path.insert(0, str(ROOT / "backend"))
from langchain_core.callbacks import get_usage_metadata_callback
from app.agents.intake import interpret
from app.database import customer_context, transaction
from app.rag.retriever import retrieve

CASES = [
    (
        "రాజమండ్రిలో 2027 ఫిబ్రవరి 14న పెళ్లి. అతిథులు 500 మంది, బడ్జెట్ ఐదు లక్షలు.",
        {
            "city": "Rajahmundry",
            "guest_count": 500,
            "budget_paise": 50000000,
            "event_date": "2027-02-14",
        },
    ),
    (
        "Rajahmundry wedding, 700 మంది. Our maximum is five lakh rupees.",
        {
            "city": "Rajahmundry",
            "guest_count": 700,
            "budget_paise": 50000000,
            "event_date": None,
        },
    ),
    (
        "Wedding in Rajahmundry on 14 February 2027. We still need to count the guests.",
        {
            "city": "Rajahmundry",
            "event_date": "2027-02-14",
            "guest_count": None,
            "budget_paise": None,
        },
    ),
    (
        "Morrampudi or Bommuru near Rajahmundry, 500 guests, date undecided.",
        {"city": "Rajahmundry", "guest_count": 500, "event_date": None},
    ),
]
QUESTIONS = [
    "Does the Morampudi hall have guest rooms?",
    "మోరంపూడి హాల్లో బయట క్యాటరింగ్ అనుమతి ఉందా?",
    "Can we bring our own caterer to Morampudi?",
]


def run():
    rows = []
    with get_usage_metadata_callback() as usage:
        for text, expected in CASES:
            start = monotonic()
            try:
                actual = interpret(text, {}).model_dump(mode="json")
                wrong = [k for k, v in expected.items() if actual.get(k) != v]
                row = {"message": text, "fields": len(expected), "wrong_fields": wrong}
            except Exception as exc:
                row = {
                    "message": text,
                    "fields": len(expected),
                    "wrong_fields": list(expected),
                    "error": type(exc).__name__,
                }
            row["seconds"] = round(monotonic() - start, 3)
            rows.append(row)
            sleep(4)
    retrieval = []
    with transaction() as db, db.transaction(force_rollback=True):
        sender = str(uuid4())
        ctx = customer_context(db, "replay", "heldout", sender, sender)
        for text in QUESTIONS:
            found = retrieve(db, ctx, text)
            hit = any(
                "six guest rooms" in item["body"] and item["page"] == 1
                for item in found
            )
            retrieval.append({"query": text, "source_page_found": hit})
    latencies = sorted(r["seconds"] for r in rows)
    result = {
        "cases": rows,
        "fields_total": sum(r["fields"] for r in rows),
        "fields_correct": sum(r["fields"] - len(r["wrong_fields"]) for r in rows),
        "inference_seconds_p50": median(latencies),
        "inference_seconds_p95_nearest_rank": latencies[
            ceil(0.95 * len(latencies)) - 1
        ],
        "groq_usage": usage.usage_metadata,
        "retrieval": retrieval,
        "recall_at_3": sum(r["source_page_found"] for r in retrieval) / len(retrieval),
    }
    (ROOT / "evals/heldout.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(
        "Correct extracted fields",
        result["fields_correct"],
        "/",
        result["fields_total"],
        "retrieval recall@3",
        result["recall_at_3"],
    )


if __name__ == "__main__":
    run()
