from time import monotonic
from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from app.agents.vendor import compare
from app.database import checkpoint
from app.workflows.owner import desk, incident


class OperationalState(TypedDict, total=False):
    objective: str
    outcome: str


def run(db, ctx, objective, **args):
    if ctx.role not in ("owner", "staff"):
        raise PermissionError("Planner required")
    authorized = {"report": "Business Intelligence", "vendor_comparison": "Vendor", "incident": "Event Operations"}
    if objective not in authorized:
        raise ValueError("Unsupported objective")
    graph = StateGraph(OperationalState)
    result = {}

    def supervisor(state):
        return {"objective": objective}

    def execute(state):
        begin = monotonic()
        if objective == "report":
            result["value"] = desk(db, ctx, args["module"])
        elif objective == "vendor_comparison":
            result["value"] = compare(db, ctx, args["service"], args["day"])
        else:
            result["value"] = incident(db, ctx, args["booking"], args["kind"])
        db.execute(
            "insert into tool_executions(business_id,workflow_key,agent,tool,outcome,elapsed_ms) values(%s,%s,%s,%s,'recorded',%s)",
            (ctx.business, workflow, authorized[objective], objective, int((monotonic() - begin) * 1000)),
        )
        return {"outcome": "recorded"}

    workflow = f"{ctx.business}:operations:{uuid4()}"
    graph.add_node("Supervisor", supervisor)
    graph.add_edge(START, "Supervisor")
    for node in authorized.values():
        graph.add_node(node, execute)
        graph.add_edge(node, END)
    graph.add_conditional_edges("Supervisor", lambda s: authorized[s["objective"]])
    with checkpoint(ctx) as saver:
        graph.compile(checkpointer=saver).invoke(
            {"objective": objective}, {"configurable": {"thread_id": workflow}, "recursion_limit": 4}
        )
    return result["value"]
