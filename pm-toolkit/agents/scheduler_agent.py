# agents/scheduler_agent.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, Any, List, DefaultDict
from collections import defaultdict
from datetime import date, timedelta

from utils.loader import BoardSnapshot, Task

DUE_SOON_DAYS = 7

@dataclass
class SchedulerResult:
    score: int
    labels: List[str]
    explanation: str

class SchedulerAgent:
    """Schedule risk: overdue, due-soon-not-started, owner WIP overload."""
    name = "scheduler"

    def run(self, snap: BoardSnapshot, m: Dict[str, Any]) -> Dict[str, Any]:
        today = date.today()
        cutoff = today + timedelta(days=DUE_SOON_DAYS)

        overdue: List[Task] = []
        due_soon: List[Task] = []
        due_soon_not_started: List[Task] = []
        wip_by_owner: DefaultDict[str, int] = defaultdict(int)

        for t in snap.tasks:
            status = (t.status or t.list_name or "").lower()
            if status == "in progress":
                wip_by_owner[t.owner] += 1

            if t.due:
                if t.due < today and status != "done":
                    overdue.append(t)
                elif today <= t.due <= cutoff and status != "done":
                    due_soon.append(t)
                    if status in ("not started", "todo", "backlog"):
                        due_soon_not_started.append(t)

        score = 0
        labels: List[str] = []
        if overdue:
            score += min(40, 10 + 5 * len(overdue)); labels.append("overdue")
        if due_soon_not_started:
            score += min(30, 5 * len(due_soon_not_started)); labels.append("due_soon_not_started")
        overloaded = [o for o, c in wip_by_owner.items() if c >= 3]
        if overloaded:
            score += min(30, 5 * len(overloaded)); labels.append("owner_overload")
        score = max(0, min(100, score))

        def ids(xs: List[Task]) -> str:
            head = ", ".join(t.id for t in xs[:5])
            return head + ("..." if len(xs) > 5 else "")

        explanation = (
            f"overdue={len(overdue)} ({ids(overdue) or '-'}) | "
            f"due_soon={len(due_soon)} | "
            f"due_soon_not_started={len(due_soon_not_started)} | "
            f"overloaded_owners={overloaded or '-'}"
        )
        return {"agent": self.name, "score": score, "labels": sorted(set(labels)), "explanation": explanation}