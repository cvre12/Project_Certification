from __future__ import annotations

import json
from pathlib import Path
from typing import Final

from project_report.writing_strategy.models import WritingStrategy
from project_report.writing_strategy.validator import validate_registry


_DEFAULT_ASSET_ROOT: Final[Path] = (
    Path(__file__).resolve().parents[2] / "assets" / "writing_strategy"
)


class WritingStrategyRegistry:
    """Immutable in-memory view of the normalized writing-strategy assets."""

    __slots__ = (
        "background_goal",
        "goal_presentation",
        "technical_solution",
        "outcomes",
    )

    def __init__(self, asset_root: Path | None = None) -> None:
        root = asset_root or _DEFAULT_ASSET_ROOT
        self.background_goal = _load_strategies(root / "background_goal.json")
        self.goal_presentation = _load_strategies(
            root / "goal_presentation.json"
        )
        self.technical_solution = _load_strategies(
            root / "technical_solution.json"
        )
        self.outcomes = _load_strategies(root / "outcomes.json")
        validate_registry(self)

    @property
    def all_strategies(self) -> tuple[WritingStrategy, ...]:
        return (
            self.background_goal
            + self.goal_presentation
            + self.technical_solution
            + self.outcomes
        )


def _load_strategies(path: Path) -> tuple[WritingStrategy, ...]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise TypeError(f"writing strategy asset must be a JSON array: {path}")
    return tuple(WritingStrategy.model_validate(item) for item in payload)


WRITING_STRATEGY_REGISTRY: Final[WritingStrategyRegistry] = (
    WritingStrategyRegistry()
)
