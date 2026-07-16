import random

from project_report.writing_strategy.models import (
    WritingStrategy,
    WritingStrategySelection,
)
from project_report.writing_strategy.registry import WRITING_STRATEGY_REGISTRY


def resolve_optional_choice(
    strategy: WritingStrategy, rng: random.Random
) -> WritingStrategy:
    """Resolve an explicit legacy table-or-numbering choice with the given RNG."""

    if strategy.table_mode != "optional_choice":
        return strategy
    choose_table = bool(rng.getrandbits(1))
    return strategy.model_copy(
        update={
            "table_mode": "required" if choose_table else "forbidden",
            "table_count": 1 if choose_table else 0,
            "numbering_mode": "forbidden" if choose_table else "required",
        }
    )


def select_writing_strategy(seed: int) -> WritingStrategySelection:
    """Select and fully resolve one strategy per report section."""

    rng = random.Random(seed)
    selected = (
        rng.choice(WRITING_STRATEGY_REGISTRY.background_goal),
        rng.choice(WRITING_STRATEGY_REGISTRY.goal_presentation),
        rng.choice(WRITING_STRATEGY_REGISTRY.technical_solution),
        rng.choice(WRITING_STRATEGY_REGISTRY.outcomes),
    )
    resolved = tuple(
        resolve_optional_choice(strategy, rng) for strategy in selected
    )
    return WritingStrategySelection(
        background_goal=resolved[0],
        goal_presentation=resolved[1],
        technical_solution=resolved[2],
        outcomes=resolved[3],
    )
