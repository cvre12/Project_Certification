from types import MappingProxyType
from typing import Mapping

from project_report.models.input import WordBudget


WEIGHTS: Mapping[str, int] = MappingProxyType(
    {
        "executive_summary": 10,
        "background_goals": 30,
        "team": 8,
        "technical_solution": 27,
        "outcomes": 17,
        "conclusion": 8,
    }
)


def allocate_word_budget(total: int) -> WordBudget:
    """Allocate an exact positive total using deterministic largest remainder."""

    if isinstance(total, bool) or not isinstance(total, int) or total <= 0:
        raise ValueError("total word count must be a positive integer")

    floors = {name: total * weight // 100 for name, weight in WEIGHTS.items()}
    remaining = total - sum(floors.values())
    ranked = sorted(
        WEIGHTS,
        key=lambda name: ((total * WEIGHTS[name]) % 100, name),
        reverse=True,
    )
    for name in ranked[:remaining]:
        floors[name] += 1

    return WordBudget(total=total, **floors)
