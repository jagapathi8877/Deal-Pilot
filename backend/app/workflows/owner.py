from decimal import Decimal
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from psycopg.types.json import Jsonb

from app.database import checkpoint, lock, policy
from app.workflows.booking import decide


def report(db, ctx):
    if ctx.role not in ("owner", "staff"):
        raise PermissionError("Staff membership required")
    row = db.execute(
        """
      with month as (select date_trunc('month',now() at time zone 'Asia/Kolkata') at time zone 'Asia/Kolkata' as start),
      deals as(select b.id,q.selling_paise,q.cost_paise from bookings b join quotations q on (q.business_id,q.id)=(b.business_id,b.quote_id),month
      where b.business_id=%(b)s and b.purpose='wedding' and b.status='confirmed' and b.created_at>=month.start)
      select (select count(*) from leads,month where business_id=%(b)s and created_at>=month.start) enquiries,
      count(*) confirmed,coalesce(sum(selling_paise),0)::bigint revenue_paise,coalesce(sum(cost_paise),0)::bigint cost_paise,
      coalesce(sum(selling_paise-cost_paise),0)::bigint contribution_paise,
      (select count(*) from action_requests where business_id=%(b)s and state='pending' and expires_at>now()) pending,
      (select count(*) from bookings where business_id=%(b)s and status='confirmed' and purpose='wedding' and starts_at>now()) upcoming
      from deals""",
        {"b": ctx.business},
    ).fetchone()
    row["margin"] = (
        str(round(Decimal(100) * row["contribution_paise"] / row["revenue_paise"], 2)) if row["revenue_paise"] else None
    )
    row["conversion"] = str(round(Decimal(100) * row["confirmed"] / row["enquiries"], 2)) if row["enquiries"] else None
    return row


MODULES = {
    "expenses": "select * from event_profitability where business_id=%s order by booking_id",
    "tool-executions": "select agent,tool,outcome,elapsed_ms,at from tool_executions where business_id=%s order by at desc",
    "jobs": "select kind,state,due_at,attempts from scheduled_jobs where business_id=%s order by due_at desc",
    "crm": "select l.id,l.status,l.score,w.details from leads l left join lateral(select details from wedding_requirements where business_id=l.business_id and lead_id=l.id order by version desc limit 1) w on true where l.business_id=%s order by created_at desc",
    "venues": "select v.code,v.name,v.area,v.capacity,v.approved,v.synthetic,r.cost_paise from venues v left join lateral(select cost_paise from venue_rates where business_id=v.business_id and venue_id=v.id order by version desc limit 1) r on true where v.business_id=%s order by v.code",
    "calendar": "select b.id,v.name as venue,b.purpose,b.status,b.starts_at,b.ends_at from bookings b join venues v on (v.business_id,v.id)=(b.business_id,b.venue_id) where b.business_id=%s order by b.starts_at",
    "packages": "select id,version,public_snapshot,selling_paise,cost_paise,valid_until from quotations where business_id=%s order by created_at desc",
    "vendors": "select v.id,v.name,v.service,r.scope_label,r.cost_paise,r.per_guest,r.available_dates::text from vendors v join vendor_rates r on (r.business_id,r.vendor_id)=(v.business_id,v.id) where v.business_id=%s order by v.name,r.cost_paise",
    "sales": "select status,count(*) as leads from leads where business_id=%s group by status order by status",
    "profitability": "select q.version,v.name,q.selling_paise,q.cost_paise,q.selling_paise-q.cost_paise contribution_paise,round((q.selling_paise-q.cost_paise)*100.0/q.selling_paise,2) margin from quotations q join venues v on (v.business_id,v.id)=(q.business_id,q.venue_id) where q.business_id=%s order by q.created_at desc",
    "operations": "select id,booking_id,scope_label,due_at,state from event_tasks where business_id=%s order by due_at",
    "payments": "select booking_id,provider,amount_paise,currency,state,synthetic,received_at from payments where business_id=%s order by received_at desc",
    "approvals": "select id,kind,quote_version,policy_version,amount_paise,state,expires_at from action_requests where business_id=%s order by created_at desc",
    "pending-approvals": "select id,kind,quote_version,amount_paise,expires_at from action_requests where business_id=%s and state='pending' and expires_at>now() order by expires_at,id",
    "monitoring": "select event_ref,agents,utterance,understood,reply,private_result,created_at from agent_runs where business_id=%s order by created_at desc",
    "opportunities": "select l.id,l.customer_id,l.status,l.score from leads l where business_id=%s and not exists(select from bookings b where b.business_id=l.business_id and b.customer_id=l.customer_id and b.status='confirmed' and b.purpose='wedding') order by l.score desc",
    "incidents": "select id,booking_id,kind,state,recommendation from event_incidents where business_id=%s order by created_at desc",
}


def desk(db, ctx, module):
    if ctx.role not in ("owner", "staff"):
        raise PermissionError("Staff membership required")
    if module == "overview":
        return report(db, ctx)
    if module == "settings":
        return policy(db, ctx.business)
    if module not in MODULES:
        raise ValueError("Unknown desk module")
    return db.execute(MODULES[module] + " limit 100", (ctx.business,)).fetchall()


def update_policy(db, ctx, version, perms, margin, discount):
    if ctx.role != "owner":
        raise PermissionError("Owner membership required")
    lock(db, ctx.business)
    old = policy(db, ctx.business)
    if version != old["version"] or set(perms) != set(old["permissions"]):
        raise ValueError("Policy changed; refresh settings")
    if not 500 <= margin <= 3500 or not 0 <= discount <= 1500:
        raise ValueError("Outside the PDF policy ranges")
    db.execute(
        """insert into business_policies select business_id,version+1,intake_enabled,approved_partner_venues_only,approved_vendors_only,booking_approval_required,payment_verification_required,customer_cost_visibility,%s from business_policies where business_id=%s and version=%s""",
        (Jsonb(perms), ctx.business, version),
    )
    db.execute("insert into pricing_policies values(%s,%s,%s,%s)", (ctx.business, version + 1, margin, discount))
    return version + 1


class ApprovalState(TypedDict, total=False):
    action: str
    result: str


def approval_graph(db, ctx, saver):
    def review(s):
        decision = interrupt({"action": s["action"], "required_role": "owner"})
        result = decide(db, ctx, s["action"], decision["decision"], decision.get("partner_reference"))
        if result == "approved":
            a = db.execute(
                "select * from action_requests where business_id=%s and id=%s", (ctx.business, s["action"])
            ).fetchone()
            if a["kind"] == "discount":
                from app.workflows.sales_graph import revise_price

                q = db.execute(
                    "select * from quotations where business_id=%s and id=%s", (ctx.business, a["quote_id"])
                ).fetchone()
                if a["amount_paise"] < q["cost_paise"]:
                    raise ValueError("Below direct cost; revise service scope before approval")
                revise_price(db, ctx, q, a["amount_paise"], "owner:" + str(a["id"]))
        return {"result": result}

    graph = StateGraph(ApprovalState)
    graph.add_node("owner_decision", review)
    graph.add_edge(START, "owner_decision")
    graph.add_edge("owner_decision", END)
    return graph.compile(checkpointer=saver)


def approval(db, ctx, action, decision=None, partner_reference=None):
    if ctx.role != "owner":
        raise PermissionError("Owner required")
    a = db.execute(
        "select state from action_requests where business_id=%s and id=%s", (ctx.business, action)
    ).fetchone()
    if not a:
        raise ValueError("Unknown approval")
    if a["state"] != "pending":
        return a["state"]
    lock(db, action)
    with checkpoint(ctx) as saver:
        graph = approval_graph(db, ctx, saver)
        config = {"configurable": {"thread_id": f"{ctx.business}:approval:{action}"}}
        if not graph.get_state(config).next:
            graph.invoke({"action": str(action)}, config)
        if decision is None:
            return "pending"
        if decision not in ("approved", "rejected"):
            raise ValueError("Invalid decision")
        return graph.invoke(Command(resume={"decision": decision, "partner_reference": partner_reference}), config)[
            "result"
        ]


RECOVERY = {
    "vendor_cancellation": "Recheck the approved replacement decorators, scope, setup deadline and new margin. Obtain owner approval and vendor acceptance.",
    "guest_count_increase": "Recheck guest count, hall capacity, catering cost and margin. Obtain a revised quote and customer and owner acceptance.",
    "rain_risk": "Confirm the forecast and covered space with the planner. Price contingency resources and escalate safety decisions.",
    "catering_delay": "Check catering ETA and meal-service dependencies. Alert the coordinator and verify approved backup availability.",
}


def incident(db, ctx, booking, kind):
    if ctx.role not in ("owner", "staff"):
        raise PermissionError("Planner required")
    if kind not in RECOVERY:
        raise ValueError("Unknown incident")
    row = db.execute(
        "select * from bookings where business_id=%s and id=%s and status='confirmed'", (ctx.business, booking)
    ).fetchone()
    if not row:
        raise ValueError("Confirmed booking required")
    plan = RECOVERY[kind]
    if kind == "vendor_cancellation":
        options = db.execute(
            """select v.name,r.scope_label,r.cost_paise from vendors v join vendor_rates r on (r.business_id,r.vendor_id)=(v.business_id,v.id)
        where v.business_id=%s and v.approved and v.service='decoration' and r.available_dates @> %s::date and
        not exists(select from event_tasks t where t.business_id=v.business_id and t.booking_id=%s and t.vendor_id=v.id) order by r.cost_paise limit 3""",
            (
                ctx.business,
                row["starts_at"].astimezone(__import__("zoneinfo").ZoneInfo("Asia/Kolkata")).date(),
                booking,
            ),
        ).fetchall()
        plan += " Candidates: " + (", ".join(x["name"] for x in options) or "none confirmed; escalate to owner") + "."
    db.execute(
        "insert into event_incidents(business_id,customer_id,booking_id,kind,booking_version,reported_by,recommendation) values(%s,%s,%s,%s,%s,%s,%s) on conflict do nothing",
        (ctx.business, row["customer_id"], booking, kind, row["version"], ctx.user, plan),
    )
    return plan
