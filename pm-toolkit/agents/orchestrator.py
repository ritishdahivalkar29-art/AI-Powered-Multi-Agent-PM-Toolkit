# agents/orchestrator.py
from __future__ import annotations
from typing import Dict, Any, List, Iterable, Tuple

from utils.loader import BoardSnapshot
from utils.metrics import compute_metrics

# Import the agents you want to orchestrate
from agents.risk_agent import RiskAgent
from agents.cost_agent import CostAgent
from agents.scheduler_agent import SchedulerAgent

# Simple registry
AGENT_REGISTRY = {
    "risk": RiskAgent,
    "cost": CostAgent,
    "scheduler": SchedulerAgent,

}

def parse_which(which: str | None) -> List[str]:
    """
    which is comma-separated list like 'risk,cost' or 'all'.
    If None or 'all', returns all registered agents.
    """
    if not which or which.strip().lower() == "all":
        return list(AGENT_REGISTRY.keys())
    return [w.strip() for w in which.split(",") if w.strip() in AGENT_REGISTRY]

def run_agents(snap: BoardSnapshot, which: Iterable[str]) -> List[Dict[str, Any]]:
    """Run selected agents and return their results list."""
    m = compute_metrics(snap)
    results: List[Dict[str, Any]] = []
    for name in which:
        agent_cls = AGENT_REGISTRY[name]
        agent = agent_cls()
        res = agent.run(snap, m)
        results.append(res)
    return results

def aggregate(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate scores/labels into a single view with a simple health score & RAG."""
    if not results:
        return {"overall_score": 0, "labels": [], "rag": "Green"}

    # Simple average of agent scores
    overall = round(sum(r.get("score", 0) for r in results) / len(results))

    # Union of labels
    labels = sorted({lab for r in results for lab in r.get("labels", [])})

    # Map overall -> RAG
    if overall >= 60:
        rag = "Red"
    elif overall >= 30:
        rag = "Amber"
    else:
        rag = "Green"

    return {"overall_score": overall, "labels": labels, "rag": rag}

def format_dashboard(results: List[Dict[str, Any]], summary: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("\n--- Multi-Agent Summary ---")
    lines.append(f"{'Agent':10} {'Score':>5}  Flags")
    for r in results:
        flags = ", ".join(r.get("labels", [])) or "-"
        lines.append(f"{r.get('agent','?'):10} {r.get('score',0):>5}  {flags}")
    lines.append("")
    lines.append(f"Overall Score: {summary['overall_score']}  |  RAG: {summary['rag']}")
    if summary["labels"]:
        lines.append(f"Combined Flags: {', '.join(summary['labels'])}")
    return "\n".join(lines)
