# utils/metrics.py
from __future__ import annotations
from datetime import date
from typing import Dict
from utils.loader import BoardSnapshot, Task

def compute_metrics(snap: BoardSnapshot) -> Dict[str, float | int | str]:
    today = date.today()
    total = len(snap.tasks)
    done = sum(1 for t in snap.tasks if t.status.lower() == "done")
    blocked = sum(1 for t in snap.tasks if t.status.lower() == "blocked")
    overdue = sum(1 for t in snap.tasks if t.due and t.due < today and t.status.lower() != "done")

    planned_cost = sum(t.planned_cost for t in snap.tasks)
    actual_cost  = sum(t.actual_cost  for t in snap.tasks)

    def pct_complete(t: Task) -> float:
        if t.status.lower() == "done": return 1.0
        if t.status.lower() == "not started": return 0.0
        if t.planned_hours > 0: return min(1.0, max(0.0, t.actual_hours / t.planned_hours))
        return 0.0

    EV = sum(t.planned_cost * pct_complete(t) for t in snap.tasks)
    PV = sum(t.planned_cost for t in snap.tasks if t.due and t.due < today)

    CPI = (EV / actual_cost) if actual_cost > 0 else 0.0
    SPI = (EV / PV) if PV > 0 else 1.0

    rag = "Green"
    if overdue > 0 or blocked > 0 or SPI < 0.95: rag = "Amber"
    if overdue > 3 or blocked > 3 or SPI < 0.85: rag = "Red"

    return {
        "total": total, "done": done, "blocked": blocked, "overdue": overdue,
        "planned_cost": round(planned_cost,2), "actual_cost": round(actual_cost,2),
        "EV": round(EV,2), "PV": round(PV,2), "CPI": round(CPI,2), "SPI": round(SPI,2),
        "RAG": rag
    }