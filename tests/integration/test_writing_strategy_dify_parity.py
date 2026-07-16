import ast
from pathlib import Path

import pytest

from project_report.writing_strategy.registry import WritingStrategyRegistry


SOURCE_CASES = (
    ("background_goal", "17666411303150", 12),
    ("goal_presentation", "17683822606340", 7),
    ("technical_solution", "17683823302440", 65),
    ("outcomes", "17683823313130", 30),
)


@pytest.fixture(scope="module")
def registry() -> WritingStrategyRegistry:
    return WritingStrategyRegistry()


def _legacy_effective_mapping(source_node: str) -> dict[int, str]:
    source_path = Path("references/dify-code") / f"{source_node}.py"
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    assignment = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "doc_type_mapping"
            for target in node.targets
        )
    )
    mapping = ast.literal_eval(assignment.value)
    assert isinstance(mapping, dict)
    return mapping


@pytest.mark.parametrize(
    ("registry_name", "source_node", "expected_count"), SOURCE_CASES
)
def test_registry_preserves_effective_dify_instructions_and_source_indices(
    registry: WritingStrategyRegistry,
    registry_name: str,
    source_node: str,
    expected_count: int,
) -> None:
    strategies = getattr(registry, registry_name)
    legacy_mapping = _legacy_effective_mapping(source_node)

    assert len(legacy_mapping) == expected_count
    assert [item.source_index for item in strategies] == list(legacy_mapping)
    assert [item.prompt_instruction for item in strategies] == list(
        legacy_mapping.values()
    )
    assert {item.source_node for item in strategies} == {source_node}


def test_duplicate_goal_key_is_removed_without_inventing_an_eighth_strategy(
    registry: WritingStrategyRegistry,
) -> None:
    legacy_mapping = _legacy_effective_mapping("17683822606340")

    assert len(registry.goal_presentation) == 7
    assert registry.goal_presentation[3].source_index == 4
    assert (
        registry.goal_presentation[3].prompt_instruction
        == legacy_mapping[4]
        == "不使用表格，可采用“小标题 + 连续说明 + 末段集中归纳关键指标”的方式，不要出现机械列表感。"
    )


def test_all_content_strategies_are_attached_to_the_technical_prompt_source(
    registry: WritingStrategyRegistry,
) -> None:
    assert len(registry.technical_solution) == 65
    assert {
        strategy.source_node for strategy in registry.technical_solution
    } == {"17683823302440"}
