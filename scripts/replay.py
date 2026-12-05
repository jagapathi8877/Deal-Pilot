"""Replay all ten printed messages. Default rolls back; live turns commit separately in the isolated QA tenant."""

import argparse
from contextlib import ExitStack
import json
import sys
from uuid import uuid4
from env_support import ROOT

sys.path.insert(0, str(ROOT / "backend"))
from app.database import customer_context, transaction
from app.agents.intake import Interpretation, interpret
from app.workflows.sales_graph import handle
from app.workflows.quotations import latest_quote


class Replayed(Exception):
    pass


def run(live=False, keep=False):
    if live and keep:
        raise ValueError("Use --keep for the printed demonstration or --live for isolated provider evaluation")
    if live:
        from app.config import settings
        settings().business_code = "GODAVARI_EVENTS_ACCEPTANCE"
    turns = json.loads((ROOT / "evals/walkthrough.json").read_text(encoding="utf8"))
    run_id = "section6-godavari-demo-v1" if keep else str(uuid4())
    trace = []
    try:
        with ExitStack() as stage:
            db = stage.enter_context(transaction())
            ctx = customer_context(db, "replay", "demo", run_id, run_id)
            if keep:
                received=db.execute("select count(*) n from inbound_events where business_id=%s and customer_id=%s and account_ref='demo'",(ctx.business,ctx.customer)).fetchone()['n']
                if received==10:
                    print('The ten-stage printed case is already present.')
                    return
                if received:raise ValueError('Incomplete stored case needs review')
            for i, (message, expected) in enumerate(turns, 1):
                if live:
                    import time

                    stage.close()
                    time.sleep(9)
                    db = stage.enter_context(transaction())
                    ctx = customer_context(db, "replay", "demo", run_id, run_id)
                parser = interpret if live else lambda *_: Interpretation(**expected)
                response = handle(
                    db, ctx, "replay", "demo", run_id, run_id + str(i), message, parser
                )
                q = latest_quote(db, ctx)
                req = db.execute(
                    "select version,details from wedding_requirements where business_id=%s and customer_id=%s order by version desc limit 1",
                    (ctx.business, ctx.customer),
                ).fetchone()
                receipt = db.execute(
                    "select understood,private_result from agent_runs where business_id=%s and customer_id=%s and event_ref=%s",
                    (ctx.business, ctx.customer, run_id + str(i)),
                ).fetchone()
                step = dict(
                    stage=i,
                    customer=message,
                    understood=receipt["understood"],
                    owner_calculation=receipt["private_result"],
                    saved=req,
                    reply=response["text"],
                    agents=response["trace"],
                    owner_quote={
                        k: q[k] for k in ("version", "selling_paise", "cost_paise")
                    }
                    if q
                    else None,
                )
                trace.append(step)
                print(
                    i, "/".join(response["trace"]), ascii(response["text"]), flush=True
                )
                if i == 1:
                    assert (
                        req["details"]["guest_count"] == 500
                        and "services" not in req["details"]
                    )
                if i == 3:
                    assert (
                        "Morampudi Convention Hall" in response["text"]
                        and "Bommuru Grand Hall" in response["text"]
                    )
                if i == 4:
                    assert (q["cost_paise"], q["selling_paise"]) == (35000000, 45000000)
                if i == 5:
                    assert (
                        req["details"]["guest_count"] == 700
                        and "simpler" in response["text"]
                    )
                if i == 6:
                    assert (q["cost_paise"], q["selling_paise"]) == (42500000, 50000000)
                if i == 7:
                    assert "manager decision" in response["text"]
                if i == 8:
                    assert "2027-02-07" in response["text"]
                if i == 9:
                    assert "pending" in response["text"]
                if i == 10:
                    assert "pending approval" in response["text"]
            assert (
                handle(
                    db,
                    ctx,
                    "replay",
                    "demo",
                    run_id,
                    run_id + "10",
                    turns[-1][0],
                    parser,
                )
                == response
            )
            if not keep and not live:
                raise Replayed
    except Replayed:
        pass
    finally:
        if trace:
            (
                ROOT / ("evals" if len(trace)==10 else "work") / ("live-trace.json" if live else "replay-trace.json")
            ).write_text(
                json.dumps(
                    {
                        "interpretation": "live Groq" if live else "reviewed fixture",
                        "turns": trace,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf8",
            )
    print("Ten-stage acceptance passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    run(args.live, args.keep)
