"""One transaction per provider update. Keep SQL rows out of checkpoint state and public responses."""

from hashlib import sha256
from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from psycopg.types.json import Jsonb

from app.agents import catalogue, intake
from app.business_logic.pricing_engine import automatic_floor, inr, margin_pct, minimum_price, whole_rupee_floor
from app.database import checkpoint, lock, policy
from app.rag.retriever import retrieve
from app.workflows.booking import accept
from app.workflows.quotations import fresh, latest_quote, request_action, save_quote
from app.workflows.visits import confirm, propose


class State(TypedDict, total=False):
    requirements: dict
    version: int
    intent: str
    missing: list
    trace: list
    reply: str
    options: list
    quote: dict
    language: str
    prior_question: str


def handle(db, ctx, provider, account, chat, event, text, interpreter=intake.interpret):
    lock(db, ctx.customer)
    digest = sha256(text.encode()).digest()
    existing = db.execute(
        "select message_hash,response from inbound_events where business_id=%s and provider=%s and account_ref=%s and event_ref=%s",
        (ctx.business, provider, account, event),
    ).fetchone()
    if existing:
        if bytes(existing["message_hash"]) != digest:
            raise ValueError("Event ID already used")
        return existing["response"]
    b, c = ctx.business, ctx.customer
    pol = policy(db, b)
    permissions = pol["permissions"]
    db.execute(
        """insert into conversations(business_id,customer_id,provider,account_ref,chat_ref)
      values(%s,%s,%s,%s,%s) on conflict do nothing""",
        (b, c, provider, account, chat),
    )
    convo = db.execute(
        "select id from conversations where business_id=%s and customer_id=%s and provider=%s and account_ref=%s and chat_ref=%s",
        (b, c, provider, account, chat),
    ).fetchone()["id"]
    db.execute(
        "insert into leads(business_id,customer_id,conversation_id,status,score) values(%s,%s,%s,'collecting',10) on conflict do nothing",
        (b, c, convo),
    )
    lead = db.execute(
        "select id from leads where business_id=%s and customer_id=%s and conversation_id=%s", (b, c, convo)
    ).fetchone()["id"]
    previous = db.execute(
        "select details,version from wedding_requirements where business_id=%s and lead_id=%s order by version desc limit 1",
        (b, lead),
    ).fetchone() or {"details": {}, "version": 0}
    previous_run = db.execute(
        "select reply from agent_runs where business_id=%s and customer_id=%s order by created_at desc limit 1", (b, c)
    ).fetchone()
    question = previous_run["reply"] if previous_run else ""
    if not permissions["enquiries"] or not pol["intake_enabled"]:
        return {"text": "The planner is handling enquiries manually.", "trace": []}
    current_quote = latest_quote(db, ctx)
    turn = interpreter(
        text,
        {
            "requirements": previous["details"],
            "last_reply": question,
            "quote_version": current_quote["version"] if current_quote else None,
            "quoted_paise": current_quote["selling_paise"] if current_quote else None,
        },
    )
    if not isinstance(turn, intake.Interpretation):
        raise TypeError("Invalid interpretation")
    if turn.city:
        locality = db.execute(
            "select distinct city,area from venues where business_id=%s and approved and lower(area)=lower(%s) and lower(city)<>lower(area)",
            (b, turn.city),
        ).fetchall()
        if len(locality) == 1:
            turn = turn.model_copy(update={"city": locality[0]["city"], "areas": turn.areas or [locality[0]["area"]]})
    private = {}

    def outcome(s, name, reply="", **fields):
        return dict(trace=s.get("trace", []) + [name], reply=reply, **fields)

    def supervisor(s):
        return outcome(s, "Supervisor", intent=turn.intent, language=turn.language)

    def requirements(s):
        req = previous["details"]
        if turn.intent in ("requirements", "quote", "simplify") or not req:
            req = intake.update_requirements(req, turn)
        version = previous["version"]
        if req != previous["details"] or version == 0:
            version += 1
            db.execute(
                "insert into wedding_requirements(business_id,customer_id,lead_id,version,policy_version,details) values(%s,%s,%s,%s,%s,%s)",
                (b, c, lead, version, pol["version"], Jsonb(req)),
            )
        missing = intake.missing(req)
        db.execute(
            "update leads set status=%s,score=%s where business_id=%s and id=%s",
            ("collecting" if missing else "qualified", intake.lead_score(req, turn.intent), b, lead),
        )
        db.execute(
            "update conversations set pending_field=%s where business_id=%s and id=%s",
            (missing[0] if missing else None, b, convo),
        )
        reply = intake.QUESTIONS[missing[0]][turn.language == "te"] if missing else ""
        return outcome(s, "Requirements", reply, requirements=req, version=version, missing=missing)

    def venue(s):
        if not permissions["venues"]:
            return outcome(s, "Venue", "Venue recommendations require owner authorization.")
        options = catalogue.venues(db, ctx, s["requirements"])
        private["options"] = options
        names = [v["name"] for v in options]
        reply = (
            "Available partner venues: " + ", ".join(names) + "."
            if names
            else "No approved hall meets the current date, capacity and preferences. May we check another date or area?"
        )
        return outcome(s, "Venue", reply, options=names)

    def budget(s):
        if not permissions["packages"]:
            return outcome(s, "Package", "The planner must authorize package preparation.")
        req = s["requirements"]
        candidates = private.get("eligible_rates")
        if candidates is None:
            candidates = catalogue.rates(db, ctx, req, False)
        result = catalogue.package(db, ctx, req, private["options"], candidates)
        if not result:
            return outcome(s, "Package", "We need current authorized service rates and selling terms before quoting.")
        v, items, cost, term = result
        price = term["selling_paise"]
        floor = minimum_price(cost, pol["margin"])
        private["pricing"] = {
            "direct_cost_paise": cost,
            "floor_paise": floor,
            "floor_whole_rupees": whole_rupee_floor(floor),
            "selling_paise": price,
            "guest_count": req["guest_count"],
            "venue": v["name"],
        }
        if price > req["budget_paise"] or floor > price:
            return outcome(
                s,
                "Package",
                f"{v['name']} accommodates {req['guest_count']} guests. The original service combination exceeds the package limit. May we keep the catering and check a simpler mandapam?",
            )
        q = save_quote(db, ctx, lead, s["version"], pol, req, v, items, cost, term, price, event)
        services = ", ".join(i["scope_label"] for i in items)
        reply = f"Quotation v{q['version']}: {inr(price)} for {req['guest_count']} guests at {v['name']}, including {services}. Subject to final availability and acceptance."
        return outcome(s, "Package", reply, quote={"id": str(q["id"]), "version": q["version"], "selling_paise": price})

    def vendor(s):
        candidates = catalogue.rates(db, ctx, s["requirements"], True)
        # The approved change concerns the mandapam. Preserve the other quoted services.
        if current_quote:
            agreed = {(item["vendor_id"], item["scope"]) for item in current_quote["rate_evidence"]}
            candidates = [
                row
                for row in candidates
                if row["service"] == "decoration" or (str(row["vendor_id"]), row["scope_label"]) in agreed
            ]
        private["eligible_rates"] = candidates
        return outcome(s, "Vendor")

    def negotiation(s):
        q = latest_quote(db, ctx)
        if not fresh(db, ctx, q):
            return outcome(s, "Negotiation", "Please request a fresh quotation before negotiating.")
        offer = turn.offer_paise
        floor = automatic_floor(
            q["cost_paise"], q["discount_basis_paise"] or q["selling_paise"], pol["margin"], pol["discount"]
        )
        private["negotiation"] = {
            "floor_paise": floor,
            "requested_paise": offer,
            "resulting_margin": str(margin_pct(q["cost_paise"], offer)),
        }
        db.execute(
            "insert into customer_offers(business_id,customer_id,quote_id,quote_version,proposed_paise) values(%s,%s,%s,%s,%s) on conflict do nothing",
            (b, c, q["id"], q["version"], offer),
        )
        if offer >= q["selling_paise"]:
            return outcome(s, "Negotiation", "Your current quotation is already lower than that amount.")
        if offer < floor or not permissions["discounts"]:
            request_action(db, ctx, q, "discount", offer)
            return outcome(
                s,
                "Negotiation",
                "I have requested a version-specific manager decision. Your current quotation still applies.",
            )
        return outcome(s, "Negotiation", revise_price(db, ctx, q, offer, event))

    def booking(s):
        q = latest_quote(db, ctx)
        if not fresh(db, ctx, q):
            return outcome(s, "Booking", "Please request a current quotation before arranging a visit or booking.")
        if turn.intent == "accept":
            if turn.offer_paise != q["selling_paise"]:
                return outcome(s, "Booking", "Please confirm the current quoted price and version.")
            return outcome(s, "Booking", accept(db, ctx, q, s["requirements"], event))
        if not permissions["visits"]:
            return outcome(s, "Booking", "Visit scheduling requires manager approval.")
        if turn.intent == "confirm_visit":
            return outcome(s, "Booking", confirm(db, ctx, q))
        reply, metadata = propose(db, ctx, q)
        if metadata:
            private["visit"] = metadata
        return outcome(s, "Booking", reply)

    def operations(s):
        rows = db.execute(
            "select status from bookings where business_id=%s and customer_id=%s order by created_at desc limit 1",
            (b, c),
        ).fetchone()
        return outcome(
            s,
            "Event Operations",
            f"Your latest reservation is {rows['status'].replace('_', ' ')}. We will share verified arrangement updates."
            if rows
            else "There is no recorded reservation yet.",
        )

    def followup(s):
        allow = turn.intent != "opt_out"
        if allow and (not turn.followup_days or not permissions["followups"]):
            return outcome(s, "Follow-up", "When would you like us to contact you?")
        db.execute(
            "insert into consent_records values(%s,%s,'follow_up',%s,now()) on conflict(business_id,customer_id,purpose) do update set allowed=excluded.allowed,updated_at=now()",
            (b, c, allow),
        )
        if not allow:
            db.execute(
                "update followups set state='cancelled' where business_id=%s and customer_id=%s and state='scheduled'",
                (b, c),
            )
            return outcome(s, "Follow-up", "Your scheduled follow-ups have been cancelled.")
        q = latest_quote(db, ctx)
        if not fresh(db, ctx, q):
            return outcome(
                s,
                "Follow-up",
                "Your contact preference is saved. We need a current quotation to schedule its follow-up.",
            )
        db.execute(
            "insert into followups(business_id,customer_id,quote_id,quote_version,due_at,consent_at) values(%s,%s,%s,%s,now()+%s*interval '1 day',now()) on conflict do nothing",
            (b, c, q["id"], q["version"], turn.followup_days),
        )
        return outcome(s, "Follow-up", f"Your agreed follow-up is scheduled in {turn.followup_days} days.")

    def knowledge(s):
        evidence = retrieve(db, ctx, text)
        from app.agents.evidence import grounded

        reply = grounded(text, evidence)
        return outcome(s, "Venue", reply)

    def clarify(s):
        return outcome(
            s,
            "Requirements",
            "I can share customer package prices and inclusions."
            if turn.intent == "private"
            else (turn.clarify or "Which wedding requirement would you like to discuss?"),
        )

    def route(s):
        if turn.intent in ("private", "clarify"):
            return "clarify"
        if turn.intent in ("followup", "opt_out"):
            return "followup"
        if turn.intent == "knowledge":
            return "knowledge"
        if turn.intent == "operations":
            return "operations"
        return "requirements" if permissions["qualify"] else "clarify"

    def after_requirements(s):
        if s["missing"]:
            return END
        return {"offer": "negotiation", "visit": "booking", "confirm_visit": "booking", "accept": "booking"}.get(
            turn.intent, "venue"
        )

    def traced(tool, fn):
        from time import monotonic

        def call(state):
            start = monotonic()
            result = fn(state)
            db.execute(
                "insert into tool_executions(business_id,workflow_key,agent,tool,outcome,elapsed_ms) values(%s,%s,%s,%s,'recorded',%s)",
                (b, f"{b}:{c}", result["trace"][-1], tool, int((monotonic() - start) * 1000)),
            )
            return result

        return call

    graph = StateGraph(State)
    for name, fn in {
        "supervisor": supervisor,
        "requirements_agent": requirements,
        "venue": venue,
        "package": budget,
        "vendor": vendor,
        "negotiation": negotiation,
        "booking": booking,
        "followup": followup,
        "operations": operations,
        "knowledge": knowledge,
        "clarify": clarify,
    }.items():
        graph.add_node(name, traced(name, fn))
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges(
        "supervisor",
        route,
        {"requirements": "requirements_agent", **{k: k for k in ("followup", "knowledge", "operations", "clarify")}},
    )
    graph.add_conditional_edges("requirements_agent", after_requirements)
    graph.add_conditional_edges(
        "venue",
        lambda s: (
            END
            if not s["options"]
            or turn.intent == "venues"
            or (turn.intent == "requirements" and not latest_quote(db, ctx))
            else ("vendor" if turn.intent == "simplify" else "package")
        ),
    )
    graph.add_edge("vendor", "package")
    for name in ("package", "negotiation", "booking", "followup", "operations", "knowledge", "clarify"):
        graph.add_edge(name, END)
    with checkpoint(ctx) as saver:
        result = graph.compile(checkpointer=saver).invoke(
            State(
                trace=[],
                requirements=previous["details"],
                version=previous["version"],
                reply="",
                options=[],
                quote={},
                missing=[],
            ),
            {"configurable": {"thread_id": f"{b}:{c}"}, "recursion_limit": 12},
        )
    response = {"text": result["reply"], "trace": result["trace"], "quote": result.get("quote", {})}
    if private.get("visit"):
        response["visit"] = private["visit"]
    db.execute(
        "insert into agent_runs(business_id,customer_id,event_ref,agents,utterance,understood,reply,private_result) values(%s,%s,%s,%s,%s,%s,%s,%s)",
        (
            b,
            c,
            event,
            result["trace"],
            text,
            Jsonb(turn.model_dump(mode="json", exclude_none=True)),
            response["text"],
            Jsonb({k: v for k, v in private.items() if k in ("pricing", "negotiation")}),
        ),
    )
    db.execute(
        "insert into inbound_events(business_id,customer_id,identity_id,provider,account_ref,event_ref,received_at,trace_id,message_hash,response) values(%s,%s,%s,%s,%s,%s,now(),%s,%s,%s)",
        (b, c, ctx.identity, provider, account, event, uuid4(), digest, Jsonb(response)),
    )
    return response


def revise_price(db, ctx, q, amount, event):
    snap = q["public_snapshot"] | {"selling_paise": amount}
    db.execute(
        """insert into quotations(business_id,customer_id,lead_id,requirement_version,policy_version,version,request_key,request_digest,venue_id,availability_id,venue_rate_version,selling_paise,cost_paise,public_snapshot,rate_evidence,valid_until,agreed_terms,terms_version,discount_basis_paise)
      select business_id,customer_id,lead_id,requirement_version,policy_version,version+1,%s,%s,venue_id,availability_id,venue_rate_version,%s,cost_paise,%s,rate_evidence,valid_until,agreed_terms,terms_version,coalesce(discount_basis_paise,selling_paise) from quotations where business_id=%s and id=%s""",
        (event, sha256(event.encode()).digest(), amount, Jsonb(snap), ctx.business, q["id"]),
    )
    return f"Revised quotation v{q['version'] + 1}: {inr(amount)}. Please review the unchanged service list before accepting."
