import pytest
from pydantic import ValidationError

from project_report.paper.models import ComposedPrompt as PaperComposedPrompt
from project_report.prompts.models import ComposedPrompt, PromptSpec
from project_report.prompts.registry import PROMPT_REGISTRY, get_prompt_spec
from project_report.prompts.validator import PromptNotFoundError


EXPECTED_PROMPT_IDS = {
    "report.title_summary.v1",
    "report.background_goals.v1",
    "report.technical_solution.v1",
    "report.outcomes_impact.v1",
    "report.conclusion.v1",
}


def test_registry_exposes_the_five_versioned_report_prompts() -> None:
    assert set(PROMPT_REGISTRY) == EXPECTED_PROMPT_IDS


@pytest.mark.parametrize(
    ("prompt_id", "source_node"),
    [
        ("report.title_summary.v1", "1766208802413"),
        ("report.background_goals.v1", "1766208886850"),
        ("report.technical_solution.v1", "1766209161151"),
        ("report.outcomes_impact.v1", "1766209161151"),
        ("report.conclusion.v1", "1770180067687"),
    ],
)
def test_registry_preserves_the_migrated_dify_source_node(
    prompt_id: str, source_node: str
) -> None:
    assert source_node in get_prompt_spec(prompt_id).source_nodes


def test_visual_style_is_not_a_content_prompt_variable() -> None:
    spec = get_prompt_spec("report.outcomes_impact.v1")

    assert "style_json" not in spec.required_inputs
    assert "visual_style" not in spec.required_inputs
    assert "html" not in spec.required_inputs
    assert "css" not in spec.required_inputs


def test_prompt_specs_are_frozen_and_reject_unknown_fields() -> None:
    spec = get_prompt_spec("report.title_summary.v1")

    with pytest.raises(ValidationError):
        spec.prompt_id = "changed"  # type: ignore[misc]

    with pytest.raises(ValidationError):
        PromptSpec(
            prompt_id="report.invalid.v1",
            source_nodes=("source",),
            required_inputs=("word_budget",),
            common_policy_files=("common/output-contract.md",),
            task_file="tasks/title-summary.md",
            output_schema_file="schemas/title-summary.schema.json",
            unexpected=True,
        )


def test_prompt_registry_raises_a_specific_error_for_unknown_ids() -> None:
    with pytest.raises(PromptNotFoundError, match="report.unknown.v1"):
        get_prompt_spec("report.unknown.v1")


def test_prompt_package_reuses_the_existing_composed_prompt_contract() -> None:
    assert ComposedPrompt is PaperComposedPrompt
