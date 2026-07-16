import random

import pytest
from pydantic import ValidationError

from project_report.writing_strategy.models import (
    WritingStrategy,
    WritingStrategySelection,
)
from project_report.writing_strategy.registry import WritingStrategyRegistry
from project_report.writing_strategy.selector import (
    resolve_optional_choice,
    select_writing_strategy,
)
from project_report.writing_strategy.validator import validate_registry


@pytest.fixture(scope="module")
def registry() -> WritingStrategyRegistry:
    return WritingStrategyRegistry()


def test_strategy_registry_counts(registry: WritingStrategyRegistry) -> None:
    assert len(registry.background_goal) == 12
    assert len(registry.goal_presentation) == 7
    assert len(registry.technical_solution) == 65
    assert len(registry.outcomes) == 30


def test_strategy_models_match_the_prompt_mapping_contract(
    registry: WritingStrategyRegistry,
) -> None:
    expected_fields = {
        "strategy_id",
        "source_node",
        "source_index",
        "prompt_instruction",
        "table_mode",
        "table_count",
        "numbering_mode",
        "structure_family",
    }

    for strategy in registry.all_strategies:
        assert set(strategy.model_dump()) == expected_fields


def test_strategy_models_are_frozen_and_reject_presentation_fields() -> None:
    strategy = WritingStrategy(
        strategy_id="technical_solution.01",
        source_node="17683823302440",
        source_index=1,
        prompt_instruction="Use a continuous technical chain.",
        table_mode="forbidden",
        table_count=0,
        numbering_mode="forbidden",
        structure_family="technical_chain",
    )

    with pytest.raises(ValidationError):
        strategy.source_index = 2  # type: ignore[misc]

    with pytest.raises(ValidationError):
        WritingStrategy(
            **strategy.model_dump(),
            palette="blue",
        )


def test_registry_validation_enforces_table_count_invariants() -> None:
    with pytest.raises(ValidationError, match="table_count must be zero"):
        WritingStrategy(
            strategy_id="invalid",
            source_node="source",
            source_index=1,
            prompt_instruction="Do not use a table.",
            table_mode="forbidden",
            table_count=1,
            numbering_mode="forbidden",
            structure_family="invalid",
        )


def test_registry_is_valid_and_has_unique_strategy_ids(
    registry: WritingStrategyRegistry,
) -> None:
    validate_registry(registry)

    strategy_ids = [item.strategy_id for item in registry.all_strategies]
    assert len(strategy_ids) == len(set(strategy_ids))


def test_select_writing_strategy_is_deterministic() -> None:
    first = select_writing_strategy(seed=12345)
    second = select_writing_strategy(seed=12345)

    assert first == second
    assert isinstance(first, WritingStrategySelection)


def test_content_strategy_is_attached_to_technical_solution() -> None:
    selection = select_writing_strategy(seed=12345)

    assert selection.technical_solution.source_node == "17683823302440"


def test_legacy_background_strategies_11_and_12_are_reachable() -> None:
    selected_indices = {
        select_writing_strategy(seed=seed).background_goal.source_index
        for seed in range(1000)
    }

    assert {11, 12} <= selected_indices


def test_optional_choice_is_resolved_from_the_provided_rng(
    registry: WritingStrategyRegistry,
) -> None:
    optional = next(
        strategy
        for strategy in registry.technical_solution
        if strategy.table_mode == "optional_choice"
    )

    choose_numbering = resolve_optional_choice(optional, random.Random(1))
    choose_table = resolve_optional_choice(optional, random.Random(0))

    assert choose_numbering.table_mode == "forbidden"
    assert choose_numbering.table_count == 0
    assert choose_numbering.numbering_mode == "required"
    assert choose_table.table_mode == "required"
    assert choose_table.table_count == 1
    assert choose_table.numbering_mode == "forbidden"


def test_only_explicit_either_or_legacy_strategies_use_optional_choice(
    registry: WritingStrategyRegistry,
) -> None:
    optional = [
        strategy
        for strategy in registry.all_strategies
        if strategy.table_mode == "optional_choice"
        or strategy.numbering_mode == "optional_choice"
    ]

    assert [(item.source_node, item.source_index) for item in optional] == [
        ("17683823302440", 22),
        ("17683823313130", 8),
        ("17683823313130", 23),
    ]


def test_selection_never_exposes_an_unresolved_optional_choice() -> None:
    for seed in range(1000):
        selection = select_writing_strategy(seed=seed)
        for strategy in selection.model_dump().values():
            assert strategy["table_mode"] != "optional_choice"
            assert strategy["numbering_mode"] != "optional_choice"


def test_writing_strategies_contain_no_visual_presentation_controls(
    registry: WritingStrategyRegistry,
) -> None:
    forbidden_fields = {
        "palette",
        "font",
        "layout",
        "columns",
        "margins",
        "typography",
        "typst",
    }

    for strategy in registry.all_strategies:
        assert forbidden_fields.isdisjoint(strategy.model_dump())
        lowered_instruction = strategy.prompt_instruction.casefold()
        assert not any(term in lowered_instruction for term in forbidden_fields)
