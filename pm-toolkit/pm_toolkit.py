from __future__ import annotations
import csv
from dataclasses import dataclass
from datetime import datetime, date
from typing import List, Optional
import typer
import os
from dataclasses import dataclass
from typing import List

from agents.risk_agent import RiskAgent
from agents.cost_agent import CostAgent
from agents.scheduler_agent import SchedulerAgent
from agents.orchestrator import parse_which, run_agents, aggregate, format_dashboard
from utils.loader import CSVProvider

from dotenv import load_dotenv
load_dotenv()


app = typer.Typer(help="Vendor-agnostic PM Toolkit (Step 1)")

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

# ---------- Provider interface ----------
class BoardProvider:
    def fetch_board(self, source: str) -> BoardSnapshot:
        """Return a BoardSnapshot from any source (csv, trello, jira...)."""
        raise NotImplementedError

# ---------- CSV provider ----------
class CSVProvider(BoardProvider):
    def fetch_board(self, path: str) -> BoardSnapshot:
        tasks: List[Task] = []
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                def to_date(s: str | None):
                    if not s: return None
                    try:
                        return datetime.strptime(s, "%Y-%m-%d").date()
                    except Exception:
                        return None
                def to_float(s: str | None, default=0.0):
                    try: return float(s)
                    except Exception: return default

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
                    project=(row.get("project") or "Default").strip()
                ))
        return BoardSnapshot(tasks=tasks)

# ---------- provider selector ----------
def get_provider(name: str) -> BoardProvider:
    name = (name or "csv").lower()
    if name == "csv":
        return CSVProvider()
    raise SystemExit(f"Provider '{name}' not implemented yet. Use csv for now.")

# ---------- CLI: load and show ----------
@app.command()
def show(
    source: str = typer.Argument(..., help="Path to CSV (e.g., data/tasks.csv)"),
    provider: str = typer.Option("csv", "--provider", "-p", help="csv | (others later)"),
    limit: int = typer.Option(5, help="How many tasks to print")
):
    """Load tasks and print a few to confirm the pipeline works."""
    snap = get_provider(provider).fetch_board(source)
    typer.secho(f"Loaded {len(snap.tasks)} tasks.", fg=typer.colors.GREEN)
    for t in snap.tasks[:limit]:
        print(f"- {t.id} | {t.project} | {t.title} | {t.status} | due={t.due} | labels={t.labels}")

#

from datetime import date

def compute_metrics(snap: BoardSnapshot) -> dict:
    today = date.today()
    total = len(snap.tasks)
    done = sum(1 for t in snap.tasks if t.status.lower() == "done")
    blocked = sum(1 for t in snap.tasks if t.status.lower() == "blocked")
    overdue = sum(1 for t in snap.tasks if t.due and t.due < today and t.status.lower() != "done")

    # Costs
    planned_cost = sum(t.planned_cost for t in snap.tasks)
    actual_cost = sum(t.actual_cost for t in snap.tasks)

    # Percent complete logic
    def percent_complete(t: Task) -> float:
        if t.status.lower() == "done":
            return 1.0
        if t.status.lower() == "not started":
            return 0.0
        if t.planned_hours > 0:
            return min(1.0, t.actual_hours / t.planned_hours)
        return 0.0

    # Earned Value (EV)
    EV = sum(t.planned_cost * percent_complete(t) for t in snap.tasks)

    # Planned Value (PV): simplistic—tasks whose due < today are assumed fully planned
    PV = sum(t.planned_cost for t in snap.tasks if t.due and t.due < today)

    # CPI & SPI
    CPI = (EV / actual_cost) if actual_cost > 0 else 0
    SPI = (EV / PV) if PV > 0 else 1

    # RAG logic
    rag = "Green"
    if overdue > 0 or blocked > 0 or SPI < 0.95:
        rag = "Amber"
    if overdue > 3 or blocked > 3 or SPI < 0.85:
        rag = "Red"

    return {
        "total": total,
        "done": done,
        "blocked": blocked,
        "overdue": overdue,
        "planned_cost": round(planned_cost, 2),
        "actual_cost": round(actual_cost, 2),
        "EV": round(EV, 2),
        "PV": round(PV, 2),
        "CPI": round(CPI, 2),
        "SPI": round(SPI, 2),
        "RAG": rag
    }


# ---- CLI command: metrics ----
@app.command()
def metrics(source: str = "data/tasks.csv", provider: str = "csv"):
    """Compute SPI, CPI, overdue/blocked counts, and RAG color."""
    snap = get_provider(provider).fetch_board(source)
    m = compute_metrics(snap)
    print("\n--- Project Metrics ---")
    for k, v in m.items():
        print(f"{k:>12}: {v}")

# ---- AI summarizer ----
import os

def env(key: str) -> str:
    """Safely load environment variables."""
    val = os.getenv(key, "")
    if not val:
        raise SystemExit(f"Missing {key} in environment. Set it via `export {key}=...` or .env file.")
    return val

def summarize_with_ai(snap: BoardSnapshot, m: dict) -> str:
    """Generate a concise project summary using GPT."""
    from openai import OpenAI
    import os

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    bullets = [
        f"RAG: {m['RAG']} | SPI={m['SPI']} | CPI={m['CPI']}",
        f"Overdue={m['overdue']} | Blocked={m['blocked']} | Done={m['done']}/{m['total']}",
        f"Planned=${m['planned_cost']:,} | Actual=${m['actual_cost']:,}"
    ]

    prompt = (
        "You are a project assistant. Write 5 short, executive-style bullet points "
        "summarizing this project's progress using the data below, then add 3 next steps.\n\n"
        f"Metrics: {bullets}\n"
        f"Sample tasks: {[t.title for t in snap.tasks[:8]]}"
    )

    #
    response = client.chat.completions.create(
        model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        messages=[
            {"role": "system", "content": "You are a concise, data-driven project manager."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.3
    )

    #
    return response.choices[0].message.content


@app.command()
def summarize(source: str = typer.Argument("data/tasks.csv"), provider: str = "csv"):
    """Summarize progress using GPT-4."""
    snap = get_provider(provider).fetch_board(source)
    m = compute_metrics(snap)
    print("\n--- Project Metrics ---")
    for k, v in m.items():
        print(f"{k:>12}: {v}")

    print("\n--- AI Summary ---")
    summary = summarize_with_ai(snap, m)
    print(summary)

#--RISK & COST AGENT--
import typer
from utils.loader import CSVProvider
from utils.metrics import compute_metrics

@app.command()
def agent(
    which: str = typer.Argument("risk", help="Which agent to run (risk|cost)"),
    source: str = typer.Option("data/tasks.csv", "--source")
):

    snap = CSVProvider().fetch_board(source)
    m = compute_metrics(snap)

    if which == "risk":
        res = RiskAgent().run(snap, m)
    elif which == "cost":
        res = CostAgent().run(snap, m)
    elif which == "scheduler":                      
        res = SchedulerAgent().run(snap, m) 
    else:
        raise SystemExit(f"Unknown agent '{which}'. Try: risk | cost")

    print(f"\n--- {which.capitalize()}Agent ---")
    for k, v in res.items():
        print(f"{k:>12}: {v}")

# -- Multi-agent orchestrator --
@app.command("agents")
def run_multi(
    which: str = typer.Option("all", "--which", help="Comma list or 'all'"),
    source: str = typer.Option("data/tasks.csv", "--source")
):
    """Run multiple agents and print a multi-agent dashboard."""
    snap = CSVProvider().fetch_board(source)
    selected = parse_which(which)
    if not selected:
        raise SystemExit("No valid agents selected. Try: --which risk,cost or --which all")

    results = run_agents(snap, selected)
    summary = aggregate(results)
    print(format_dashboard(results, summary))


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        app()  # Run Typer CLI normally
    else:
        # Fallback when no command is given
        print("No arguments provided — computing metrics for default data/tasks.csv\n")
        snap = CSVProvider().fetch_board("data/tasks.csv")
        m = compute_metrics(snap)
        for k, v in m.items():
            print(f"{k:>12}: {v}")