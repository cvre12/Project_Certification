from types import MappingProxyType
from typing import Final, Mapping

from project_report.prompts.models import PromptSpec
from project_report.prompts.validator import PromptNotFoundError


_COMMON_POLICY_FILES: Final[tuple[str, ...]] = (
    "common/output-contract.md",
    "common/fact-boundary.md",
    "common/primary-organization.md",
    "common/no-dates.md",
    "common/word-budget.md",
    "common/writing-strategy.md",
    "common/json-schema.md",
)

_REQUIRED_INPUTS: Final[tuple[str, ...]] = (
    "primary_organization",
    "business_context",
    "technical_facts",
    "team",
    "word_budget",
    "writing_strategy",
)


def _spec(
    prompt_id: str,
    source_node: str,
    task_file: str,
    output_schema_file: str,
) -> PromptSpec:
    return PromptSpec(
        prompt_id=prompt_id,
        source_nodes=(source_node,),
        required_inputs=_REQUIRED_INPUTS,
        common_policy_files=_COMMON_POLICY_FILES,
        task_file=task_file,
        output_schema_file=output_schema_file,
    )


PROMPT_REGISTRY: Mapping[str, PromptSpec] = MappingProxyType(
    {
        spec.prompt_id: spec
        for spec in (
            _spec(
                "report.title_summary.v1",
                "1766208802413",
                "tasks/title-summary.xml",
                "schemas/title-summary.schema.json",
            ),
            _spec(
                "report.background_goals.v1",
                "1766208886850",
                "tasks/background-goals.md",
                "schemas/background-goals.schema.json",
            ),
            _spec(
                "report.technical_solution.v1",
                "1766209161151",
                "tasks/technical-solution.md",
                "schemas/technical-solution.schema.json",
            ),
            _spec(
                "report.outcomes_impact.v1",
                "1766209161151",
                "tasks/outcomes-impact.md",
                "schemas/outcomes-impact.schema.json",
            ),
            _spec(
                "report.conclusion.v1",
                "1770180067687",
                "tasks/conclusion.xml",
                "schemas/conclusion.schema.json",
            ),
        )
    }
)


def get_prompt_spec(prompt_id: str) -> PromptSpec:
    """Return the immutable specification for an exact versioned prompt ID."""

    try:
        return PROMPT_REGISTRY[prompt_id]
    except KeyError as exc:
        raise PromptNotFoundError(f"unknown prompt ID: {prompt_id}") from exc
