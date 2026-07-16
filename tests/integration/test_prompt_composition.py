import json

import pytest

from project_report.prompts.composer import compose_prompt
from project_report.prompts.registry import PROMPT_REGISTRY
from project_report.prompts.validator import PromptVariableError


def sample_variables() -> dict[str, object]:
    return {
        "primary_organization": "Northstar Grid Systems",
        "business_context": {
            "company_name": "Northstar Grid Systems",
            "company_business": "Industrial energy optimization",
        },
        "technical_facts": [
            {
                "fact_id": "fact-001",
                "statement": "The optimizer reduced peak demand by 12 percent.",
                "source_pages": [4, 5],
            }
        ],
        "team": [
            {
                "name": "Avery Calder",
                "responsibilities": ["Optimization model validation"],
            }
        ],
        "word_budget": 1200,
        "writing_strategy": "Use a problem-to-solution narrative with concise subsections.",
    }


def test_prompt_composer_uses_fixed_policy_order() -> None:
    prompt = compose_prompt("report.technical_solution.v1", sample_variables())
    positions = [
        prompt.system.index(marker)
        for marker in (
            "OUTPUT CONTRACT",
            "FACT BOUNDARY",
            "PRIMARY ORGANIZATION",
            "NO DATES",
            "SECTION TASK",
            "WORD BUDGET",
            "WRITING STRATEGY",
            "JSON SCHEMA",
        )
    ]

    assert positions == sorted(positions)


def test_prompt_composer_rejects_missing_required_variables() -> None:
    variables = sample_variables()
    del variables["word_budget"]

    with pytest.raises(
        PromptVariableError, match=r"missing prompt variables: \['word_budget'\]"
    ):
        compose_prompt("report.background_goals.v1", variables)


@pytest.mark.parametrize("forbidden_name", ["style_json", "visual_style", "html", "css"])
def test_prompt_composer_rejects_visual_presentation_variables(
    forbidden_name: str,
) -> None:
    variables = sample_variables()
    variables[forbidden_name] = {"accent": "blue"}

    with pytest.raises(PromptVariableError, match=forbidden_name):
        compose_prompt("report.outcomes_impact.v1", variables)


def test_prompt_composer_rejects_nested_visual_presentation_variables() -> None:
    variables = sample_variables()
    variables["business_context"] = {
        "company_name": "Northstar Grid Systems",
        "style_json": {"accent": "blue"},
    }

    with pytest.raises(PromptVariableError, match="style_json"):
        compose_prompt("report.title_summary.v1", variables)


def test_composed_prompt_contains_common_content_policies() -> None:
    system = compose_prompt("report.conclusion.v1", sample_variables()).system

    for policy in (
        "English only",
        "Do not disclose the writing process",
        "Do not attribute the report to a paper",
        "Do not mention patents or intellectual property",
        "unsupported organizations",
        "geographies",
        "currencies",
        "amounts",
        "Use only supported quantitative claims",
        "Northstar Grid Systems",
        "human-authored professional report",
    ):
        assert policy in system


def test_fact_boundary_exhaustively_prohibits_paper_artifacts() -> None:
    system = compose_prompt("report.technical_solution.v1", sample_variables()).system
    lowered = system.lower()

    for prohibited_artifact in (
        "paper titles",
        "authors",
        "affiliations",
        "doi values",
        "journal",
        "conference",
        "publication details",
        "references",
        "citations",
        "patents",
        "intellectual property identifiers",
        "formulas",
        "equations",
        "figures",
        "tables",
        "captions",
    ):
        assert prohibited_artifact in lowered


def test_prompt_composer_rejects_top_level_string_presentation_controls() -> None:
    variables = sample_variables()
    variables["writing_strategy"] = "Render the report as HTML and apply CSS rules."

    with pytest.raises(PromptVariableError) as exc_info:
        compose_prompt("report.background_goals.v1", variables)

    assert str(exc_info.value) == (
        "visual presentation controls are not allowed in content prompts: "
        "['css', 'html']"
    )


def test_prompt_composer_rejects_nested_string_presentation_controls() -> None:
    variables = sample_variables()
    variables["technical_facts"] = [
        {
            "statement": (
                "Apply style_json settings and visual-style control instructions."
            )
        }
    ]

    with pytest.raises(PromptVariableError) as exc_info:
        compose_prompt("report.outcomes_impact.v1", variables)

    assert str(exc_info.value) == (
        "visual presentation controls are not allowed in content prompts: "
        "['style_json', 'visual_style']"
    )


def test_presentation_validation_preserves_normal_professional_content() -> None:
    variables = sample_variables()
    variables["business_context"] = {
        "company_name": "Northstar Grid Systems",
        "company_business": (
            "Accessible control systems use cascading optimization logic."
        ),
    }

    prompt = compose_prompt("report.conclusion.v1", variables)

    assert "Accessible control systems" in prompt.system


@pytest.mark.parametrize("prompt_id", sorted(PROMPT_REGISTRY))
def test_registered_task_templates_do_not_expose_internal_provenance(
    prompt_id: str,
) -> None:
    prompt = compose_prompt(prompt_id, sample_variables())
    spec = PROMPT_REGISTRY[prompt_id]
    lowered = prompt.system.lower()

    assert "dify" not in lowered
    assert "migrate" not in lowered
    assert "migration" not in lowered
    for source_node in spec.source_nodes:
        assert source_node not in prompt.system


def test_composed_prompt_loads_schema_and_serializes_unicode_user_data() -> None:
    variables = sample_variables()
    variables["business_context"] = {
        "company_name": "Northstar Grid Systems",
        "company_business": "电力系统优化",
    }

    prompt = compose_prompt("report.title_summary.v1", variables)

    assert prompt.response_schema["title"] == "ReportTitleSummary"
    assert prompt.response_schema["additionalProperties"] is False
    assert "电力系统优化" in prompt.user
    assert json.loads(prompt.user) == variables
    assert json.dumps(prompt.response_schema, ensure_ascii=False, indent=2) in prompt.system


@pytest.mark.parametrize("prompt_id", sorted(PROMPT_REGISTRY))
def test_content_prompts_exclude_visual_style_and_web_presentation_language(
    prompt_id: str,
) -> None:
    prompt = compose_prompt(prompt_id, sample_variables())
    combined = f"{prompt.system}\n{prompt.user}".lower()

    assert "style_json" not in combined
    assert "visual_style" not in combined
    assert "html" not in combined
    assert "css" not in combined
