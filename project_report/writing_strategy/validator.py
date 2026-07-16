from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Final

from project_report.writing_strategy.models import WritingStrategy

if TYPE_CHECKING:
    from project_report.writing_strategy.registry import WritingStrategyRegistry


_REGISTRY_CONTRACT: Final[
    tuple[tuple[str, str, int], ...]
] = (
    ("background_goal", "17666411303150", 12),
    ("goal_presentation", "17683822606340", 7),
    ("technical_solution", "17683823302440", 65),
    ("outcomes", "17683823313130", 30),
)


def validate_registry(registry: "WritingStrategyRegistry") -> None:
    """Validate counts, provenance, ordering, and cross-registry uniqueness."""

    seen_ids: set[str] = set()
    for registry_name, source_node, expected_count in _REGISTRY_CONTRACT:
        strategies = getattr(registry, registry_name)
        _validate_group(
            registry_name,
            strategies,
            source_node=source_node,
            expected_count=expected_count,
        )
        for strategy in strategies:
            if strategy.strategy_id in seen_ids:
                raise ValueError(
                    f"duplicate writing strategy ID: {strategy.strategy_id}"
                )
            seen_ids.add(strategy.strategy_id)


def _validate_group(
    registry_name: str,
    strategies: Sequence[WritingStrategy],
    *,
    source_node: str,
    expected_count: int,
) -> None:
    if len(strategies) != expected_count:
        raise ValueError(
            f"{registry_name} must contain {expected_count} strategies"
        )

    expected_indices = list(range(1, expected_count + 1))
    actual_indices = [strategy.source_index for strategy in strategies]
    if actual_indices != expected_indices:
        raise ValueError(
            f"{registry_name} source indices must be {expected_indices}"
        )

    actual_nodes = {strategy.source_node for strategy in strategies}
    if actual_nodes != {source_node}:
        raise ValueError(
            f"{registry_name} strategies must use source node {source_node}"
        )
