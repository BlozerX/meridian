import asyncio
import math
import time
from datetime import date
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from apps.api.analytics import anomalies, compare_periods, forecast
from apps.api.metrics import METRICS
from apps.api.models import Session
from apps.api.providers import Plan, make_plan
from apps.api.retrieval import search
from apps.api.security import Principal
from apps.api.sql import execute_sql


class State(TypedDict, total=False):
    question: str
    user: dict
    plan: dict
    usage: dict
    evidence: list[dict]
    citations: list[dict]
    analysis: dict
    verified: bool
    issues: list[str]
    report: dict
    retry: int


async def planning(state: State):
    plan, usage = await make_plan(state["question"])
    user = Principal(**state["user"])
    if user.region and plan.region and user.region != plan.region:
        return {"plan": Plan(intent="unknown", region=user.region).model_dump(), "issues": ["Requested region is outside your access scope"], "usage": usage}
    if user.role == "operations" and plan.intent in {"revenue", "profit", "returns", "forecast"}:
        return {"plan": Plan(intent="unknown").model_dump(), "issues": ["Your role does not permit sales analytics"], "usage": usage}
    plan.region = user.region or plan.region
    date.fromisoformat(plan.start)
    date.fromisoformat(plan.end)
    if plan.start > plan.end:
        raise ValueError("Invalid date range")
    return {"plan": plan.model_dump(), "usage": usage, "issues": [], "retry": 0}


def scope(plan, column="date"):
    region = f" AND region = '{plan['region']}'" if plan["region"] else ""
    return f"{column} >= '{plan['start']}' AND {column} <= '{plan['end']}'{region}"


def query_specs(plan):
    intent = plan["intent"]
    where = scope(plan)
    specs = []
    if intent in {"revenue", "profit", "returns"}:
        specs.append(("monthly_sales", f"SELECT SUBSTR(date,1,7) AS period, {METRICS['revenue']['formula']} AS revenue, SUM(cost) AS cost, SUM(units) AS units, {METRICS['gross_profit']['formula']} AS gross_profit FROM fact_sales WHERE {where} GROUP BY SUBSTR(date,1,7) ORDER BY period"))
    if intent in {"revenue", "inventory"}:
        specs.append(("inventory", f"SELECT SUBSTR(date,1,7) AS period, COUNT(*) AS snapshots, SUM(lost_units) AS lost_units, {METRICS['stockout_rate']['formula']} AS stockout_rate FROM fact_inventory WHERE {where} GROUP BY SUBSTR(date,1,7) ORDER BY period"))
        specs.append(("lost_sales", f"SELECT SUM(i.lost_units * p.price) AS estimated_lost_sales FROM fact_inventory i JOIN dim_product p ON i.product_id=p.id WHERE {scope(plan, 'i.date')}"))
    if intent in {"supplier", "revenue"}:
        specs.append(("deliveries", f"SELECT supplier_id, COUNT(*) AS deliveries, AVG(late_days) AS mean_late_days, {METRICS['supplier_on_time_rate']['formula']} AS on_time_rate, SUM(CASE WHEN late_days > 3 THEN order_value * MIN((late_days-3)*0.01,0.10) ELSE 0 END) AS potential_credit FROM fact_deliveries WHERE {where} GROUP BY supplier_id ORDER BY mean_late_days DESC"))
    if intent == "returns":
        specs.append(("returns", f"SELECT SUBSTR(date,1,7) AS period, SUM(units) AS returned_units FROM fact_returns WHERE {where} GROUP BY SUBSTR(date,1,7) ORDER BY period"))
    if intent == "forecast":
        region = f" WHERE region = '{plan['region']}'" if plan["region"] else ""
        specs.append(("daily_units", f"SELECT date, SUM(units) AS units FROM fact_sales{region} GROUP BY date ORDER BY date DESC LIMIT 180"))
    return specs


def structured(state: State):
    user = Principal(**state["user"])
    evidence = []
    with Session() as session:
        for name, query in query_specs(state["plan"]):
            result = execute_sql(session, user, query)
            result.update({"id": name, "citation": f"sql:{name}"})
            evidence.append(result)
    return {"evidence": evidence}


def retrieval(state: State):
    user = Principal(**state["user"])
    query = state["question"]
    if state["plan"]["intent"] == "supplier":
        query += " delivery agreement grace credit percent order value"
    with Session() as session:
        citations = search(session, user, query)
    return {"citations": citations}


def analytical(state: State):
    rows = {e["id"]: e["rows"] for e in state.get("evidence", [])}
    analysis = {}
    if "monthly_sales" in rows:
        analysis["period_comparison"] = compare_periods(rows["monthly_sales"])
        analysis["anomalies"] = anomalies(rows["monthly_sales"])
    if "daily_units" in rows:
        analysis["forecast"] = forecast(sorted(rows["daily_units"], key=lambda r: r["date"]))
    if "returns" in rows:
        sales = {r["period"]: r["units"] for r in rows["monthly_sales"]}
        analysis["return_rates"] = [{**r, "rate": r["returned_units"] / sales[r["period"]] if sales.get(r["period"]) else None} for r in rows["returns"]]
    return {"analysis": analysis}


def verification(state: State):
    issues = list(state.get("issues", []))
    for evidence in state.get("evidence", []):
        if evidence["truncated"]:
            issues.append("Evidence was truncated")
        for row in evidence["rows"]:
            for value in row.values():
                if isinstance(value, float) and not math.isfinite(value):
                    issues.append("Non-finite numerical result")
            if "gross_profit" in row and not math.isclose(row["gross_profit"], row["revenue"] - row["cost"], abs_tol=.01):
                issues.append("Gross profit reconciliation failed")
    comparison = state.get("analysis", {}).get("period_comparison", {})
    if comparison.get("available"):
        source = next(e for e in state["evidence"] if e["id"] == "monthly_sales")["rows"]
        if not math.isclose(comparison["change"], source[-1]["revenue"] - source[-2]["revenue"], abs_tol=.01):
            issues.append("Period change reconciliation failed")
    if state["plan"]["intent"] == "supplier" and not any("grace" in c["text"].lower() and "1 percent" in c["text"].lower() for c in state.get("citations", [])):
        issues.append("Contractual credit conditions were not retrieved; do not treat computed credit as applicable")
    has_evidence = any(e["rows"] for e in state.get("evidence", [])) or bool(state.get("citations"))
    return {"verified": bool(has_evidence and not issues), "issues": issues}


def replan(state: State):
    return {"retry": state.get("retry", 0) + 1, "question": state["question"] + " supplier delivery agreement credit grace terms"}


def reporting(state: State):
    verified = state.get("verified", False)
    findings = []
    if verified:
        for evidence in state.get("evidence", []):
            if evidence["id"] == "monthly_sales":
                for row in evidence["rows"]:
                    findings.append({"text": f"{row['period']}: recorded revenue INR {row['revenue']:,.2f}; gross profit INR {row['gross_profit']:,.2f}.", "citations": [evidence["citation"]]})
            elif evidence["id"] == "inventory":
                for row in evidence["rows"]:
                    findings.append({"text": f"{row['period']}: {row['stockout_rate']:.1%} of sampled snapshots had zero stock; {row['lost_units']:,.0f} units of unmet demand.", "citations": [evidence["citation"]]})
            elif evidence["id"] == "lost_sales" and evidence["rows"][0]["estimated_lost_sales"] is not None:
                findings.append({"text": f"Estimated lost sales: INR {evidence['rows'][0]['estimated_lost_sales']:,.2f}. Assumes every recorded unmet unit would sell at catalog price.", "citations": [evidence["citation"]]})
            elif evidence["id"] == "deliveries":
                for row in evidence["rows"][:5]:
                    text = f"Supplier {row['supplier_id']}: {row['mean_late_days']:.2f} mean late days; {row['on_time_rate']:.1%} on time."
                    findings.append({"text": text, "citations": [evidence["citation"]]})
        for citation in state.get("citations", [])[:3]:
            findings.append({"text": citation["text"], "citations": [citation["chunk_id"]], "kind": "source excerpt (untrusted document content)"})
    return {"report": {"title": "Investigation report", "status": "verified" if verified else "insufficient_evidence", "scope": state["plan"].get("region") or "Authorized enterprise", "period": [state["plan"]["start"], state["plan"]["end"]], "summary": "Computed warehouse results and retrieved source excerpts are shown below." if verified else "There is insufficient authorized evidence to answer this question reliably.", "findings": findings, "recommendations": ["Review replenishment and supplier service levels against the evidence before taking action."] if verified and state["plan"]["intent"] in {"revenue", "supplier", "inventory"} else [], "limitations": ["All business data is synthetic.", "Associations do not establish causation.", "Offline planner supports a bounded intent vocabulary; default period is September–October 2025.", *state.get("issues", [])], "analysis": state.get("analysis", {}), "usage": state.get("usage", {})}}


def build_graph(verify=True):
    graph = StateGraph(State)
    for name, fn in [("planning", planning), ("sql", structured), ("retrieval", retrieval), ("analytics", analytical), ("verification", verification), ("replan", replan), ("reporting", reporting)]:
        graph.add_node(name, fn)
    graph.add_edge(START, "planning")
    graph.add_conditional_edges("planning", lambda s: "reporting" if s["plan"]["intent"] == "unknown" else "retrieval" if s["plan"]["intent"] == "document" else "sql")
    graph.add_conditional_edges("sql", lambda s: "retrieval" if s["plan"]["retrieve"] else "analytics")
    graph.add_edge("retrieval", "analytics")
    graph.add_edge("analytics", "verification" if verify else "reporting")
    graph.add_conditional_edges("verification", lambda s: "replan" if not s["verified"] and s["plan"]["intent"] == "supplier" and s.get("retry", 0) < 1 else "reporting")
    graph.add_edge("replan", "retrieval")
    graph.add_edge("reporting", END)
    return graph.compile()


GRAPH = build_graph()


async def run_investigation(question: str, user: Principal, emit=None, cancel=None):
    state: State = {"question": question, "user": user.__dict__}
    started = time.perf_counter()
    from apps.api.config import settings
    async with asyncio.timeout(settings().investigation_timeout):
        async for change in GRAPH.astream(state, config={"recursion_limit": settings().max_steps}, stream_mode="updates"):
            if cancel and cancel():
                raise asyncio.CancelledError()
            for node, update in change.items():
                state.update(update)
                event = {"node": node, "elapsed_ms": round((time.perf_counter() - started) * 1000, 2), "summary": {"planning": "Selected metrics, scope and evidence sources", "sql": "Executed validated queries over authorized records", "retrieval": "Ranked authorized document chunks", "analytics": "Computed deterministic statistics", "verification": "Checked numerical consistency and evidence requirements", "reporting": "Prepared cited report", "replan": "Expanded retrieval to resolve missing contract evidence"}[node]}
                if emit:
                    await emit(event, state)
    return state
