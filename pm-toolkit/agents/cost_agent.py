
from dataclasses import dataclass
from typing import Dict, Any, List
from utils.loader import BoardSnapshot

@dataclass
class CostResult:
    score: int
    labels: List[str]
    explanation: str

class CostAgent:
    """
    Budget & efficiency check:
      - Compares planned vs actual cost (budget variance)
      - Looks at CPI for cost efficiency vs value delivered
    """
    name = "cost"

    def run(self, snap: BoardSnapshot, m: Dict[str, Any]) -> Dict[str, Any]:
        planned = float(m.get("planned_cost", 0.0))
        actual  = float(m.get("actual_cost",  0.0))
        cpi     = float(m.get("CPI",          1.0))

        variance = actual - planned               # + = overspend, - = underspend
        variance_pct = (variance / planned) if planned > 0 else 0.0

        labels: List[str] = []
        score = 0

        # Budget deviation
        if variance_pct > 0.05:                      # >5% over budget
            score += int((variance_pct - 0.05) * 200) + 10
            labels.append("over_budget")
        elif variance_pct < -0.05:                   # >5% under budget
            # Not strictly a risk, but can hide delays/scope issues
            score += int(min(10, abs(variance_pct) * 50))
            labels.append("under_spend")

        # Cost efficiency (relative to value delivered)
        if cpi < 1.0:
            score += int((1.0 - cpi) * 120)          # worse CPI -> higher score
            labels.append("efficiency_risk")
        elif cpi > 1.1:
            labels.append("cost_efficiency_good")

        # Clamp to 0..100
        score = max(0, min(100, score))

        def money(x: float) -> str:
            return f"${x:,.0f}"

        explanation = (
            f"Planned={money(planned)} | Actual={money(actual)} "
            f"| Variance={money(variance)} ({variance_pct:.1%}) | CPI={cpi:.2f}"
        )
        return {"agent": self.name, "score": score, "labels": sorted(set(labels)), "explanation": explanation}
