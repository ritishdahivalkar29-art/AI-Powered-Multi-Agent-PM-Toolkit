# agents/risk_agent.py
from dataclasses import dataclass
from typing import Dict, Any, List
from utils.loader import BoardSnapshot

@dataclass
class RiskResult:
    score: int
    labels: List[str]
    explanation: str

class RiskAgent:
    """Heuristic risk agent (no LLM)."""
    name = "risk"

    def run(self, snap: BoardSnapshot, m: Dict[str, Any]) -> Dict[str, Any]:
        total = max(1, int(m.get("total", 0)))
        blocked = int(m.get("blocked", 0))
        overdue = int(m.get("overdue", 0))
        cpi = float(m.get("CPI", 1.0))
        spi = float(m.get("SPI", 1.0))

        labels: List[str] = []
        score = 0

        if cpi < 0.95:
            score += int((0.95 - cpi) * 100)
            labels.append("cost_overrun")
        if spi < 0.95:
            score += int((0.95 - spi) * 100)
            labels.append("schedule_slip")

        blocked_pct = blocked / total
        overdue_pct = overdue / total
        if blocked_pct > 0.25:
            score += int((blocked_pct - 0.25) * 200) + 10
            labels.append("blocked_work")
        if overdue_pct > 0.15:
            score += int((overdue_pct - 0.15) * 200) + 10
            labels.append("overdue_work")

        score = max(0, min(100, score))
        explanation = f"CPI={cpi} | SPI={spi} | blocked={blocked}/{total} | overdue={overdue}/{total}"
        return {"agent": self.name, "score": score, "labels": sorted(set(labels)), "explanation": explanation}