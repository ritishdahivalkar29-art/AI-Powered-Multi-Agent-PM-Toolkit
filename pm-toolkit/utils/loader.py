# utils/loader.py
from __future__ import annotations
import csv
from dataclasses import dataclass
from datetime import datetime, date
from typing import List, Optional

@dataclass
class Task:
    id: str
    title: str
    desc: str
    status: str
    list_name: str
    labels: List[str]
    due: Optional[date]
    owner: str
    planned_hours: float
    actual_hours: float
    planned_cost: float
    actual_cost: float
    project: str

@dataclass
class BoardSnapshot:
    tasks: List[Task]

class CSVProvider:
    def fetch_board(self, path: str) -> BoardSnapshot:
        tasks: List[Task] = []
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                def to_date(s: str | None):
                    if not s:
                        return None
                    try:
                        return datetime.strptime(s, "%Y-%m-%d").date()
                    except Exception:
                        return None

                def to_float(s: str | None, default=0.0):
                    try:
                        return float(s)
                    except Exception:
                        return default

                tasks.append(Task(
                    id=(row.get("id") or "").strip(),
                    title=(row.get("title") or "").strip(),
                    desc=(row.get("desc") or "").strip(),
                    status=(row.get("status") or row.get("list") or "").strip(),
                    list_name=(row.get("list") or row.get("status") or "").strip(),
                    labels=[t.strip() for t in (row.get("labels") or "").split(",") if t.strip()],
                    due=to_date(row.get("due")),
                    owner=(row.get("owner") or "").strip(),
                    planned_hours=to_float(row.get("planned_hours")),
                    actual_hours=to_float(row.get("actual_hours")),
                    planned_cost=to_float(row.get("planned_cost")),
                    actual_cost=to_float(row.get("actual_cost")),
                    project=(row.get("project") or "Default").strip(),
                ))
        return BoardSnapshot(tasks=tasks)