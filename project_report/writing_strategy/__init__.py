"""Deterministic structural writing-strategy selection."""

from project_report.writing_strategy.models import (
    WritingStrategy,
    WritingStrategySelection,
)
from project_report.writing_strategy.selector import select_writing_strategy

__all__ = [
    "WritingStrategy",
    "WritingStrategySelection",
    "select_writing_strategy",
]
