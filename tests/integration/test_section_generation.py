import json

import pytest

from project_report.paper.models import ComposedPrompt
from project_report.prompts.registry import PROMPT_REGISTRY
from project_report.report.generate import generate_section
from project_report.report.json_schema import (
    JSONSchemaValidationError,
    validate_json_schema,
)
from project_report.report.models import ExecutiveSummarySection, TechnicalSolutionSection
from project_report.writing_strategy.models import WritingStrategy, WritingStrategySelection


class RecordingModelClient:
    def __init__(self, response: object) -> None:
        self.response = response
        self.prompts: list[ComposedPrompt] = []

    def generate(self, prompt: ComposedPrompt) -> object:
        self.prompts.append(prompt)
        return self.response


def _strategy() -> WritingStrategy:
    return WritingStrategy(
        strategy_id="technical_solution.01",
        source_node="17683823302440",
        source_index=1,
        prompt_instruction="Use a continuous technical chain.",
        table_mode="forbidden",
        table_count=0,
        numbering_mode="forbidden",
        structure_family="technical_chain",
    )


def _context() -> dict[str, object]:
    return {
        "primary_organization": "Northbridge Systems",
        "business_context": {
            "company_name": "Northbridge Systems",
            "company_business": "Industrial validation systems",
        },
        "technical_facts": [
            {
                "fact_id": "fact-001",
                "statement": "The system isolates validation from deployment.",
            }
        ],
        "team": [
            {
                "name": "Iris Vale",
                "responsibilities": "System validation",
            }
        ],
        "word_budget": 80,
        "writing_strategy": _strategy(),
    }


def test_generate_section_uses_registered_composed_prompt_and_typed_schema() -> None:
    client = RecordingModelClient(
        json.dumps(
            {
                "section_title": "Technical Solution",
                "paragraphs": [
                    "The system isolates validation from deployment."
                ],
                "modules": ["Validation Layer"],
                "numbered_items": [],
                "table": None,
                "used_fact_ids": ["fact-001"],
            }
        )
    )

    section = generate_section(
        "technical_solution",
        _context(),
        PROMPT_REGISTRY,
        client,
    )

    assert isinstance(section, TechnicalSolutionSection)
    assert section.modules == ("Validation Layer",)
    assert section.used_fact_ids == ("fact-001",)
    assert len(client.prompts) == 1
    assert isinstance(client.prompts[0], ComposedPrompt)
    assert client.prompts[0].response_schema["title"] == "ReportTechnicalSolution"
    assert json.loads(client.prompts[0].user)["writing_strategy"] == _strategy().model_dump()


def test_generate_section_honors_the_supplied_registry() -> None:
    client = RecordingModelClient({})

    with pytest.raises(KeyError, match="technical_solution"):
        generate_section("technical_solution", _context(), {}, client)

    assert client.prompts == []


def test_generate_section_rejects_unknown_section_id() -> None:
    with pytest.raises(ValueError, match="unknown report section"):
        generate_section("appendix", _context(), PROMPT_REGISTRY, RecordingModelClient({}))


def test_generate_section_rejects_incomplete_model_objects() -> None:
    client = RecordingModelClient(
        {
            "section_title": "Technical Solution",
            "paragraphs": ["Bounded content."],
        }
    )

    with pytest.raises(ValueError, match="modules"):
        generate_section("technical_solution", _context(), PROMPT_REGISTRY, client)


def test_generate_section_enforces_all_static_schema_required_fields() -> None:
    client = RecordingModelClient(
        {
            "section_title": "Technical Solution",
            "paragraphs": ["Bounded content."],
            "modules": [],
            "table": None,
            "used_fact_ids": [],
        }
    )

    with pytest.raises(ValueError, match="numbered_items"):
        generate_section("technical_solution", _context(), PROMPT_REGISTRY, client)


def test_generation_prompt_contains_frozen_strategy_without_style_controls() -> None:
    client = RecordingModelClient(
        {
            "section_title": "Technical Solution",
            "paragraphs": ["Bounded content."],
            "modules": [],
            "numbered_items": [],
            "table": None,
            "used_fact_ids": [],
        }
    )

    generate_section("technical_solution", _context(), PROMPT_REGISTRY, client)

    user_payload = json.loads(client.prompts[0].user)
    assert set(user_payload["writing_strategy"]) == {
        "strategy_id",
        "source_node",
        "source_index",
        "prompt_instruction",
        "table_mode",
        "table_count",
        "numbering_mode",
        "structure_family",
    }
    assert all(
        forbidden not in client.prompts[0].system.casefold()
        for forbidden in ("palette", "page layout", "typst source", "css")
    )


def test_title_summary_generation_preserves_proposed_document_title() -> None:
    client = RecordingModelClient(
        {
            "document_title": "Reliable Validation Architecture",
            "section_title": "Executive Summary",
            "paragraphs": ["The architecture isolates validation concerns."],
            "numbered_items": [],
            "used_fact_ids": ["fact-001"],
        }
    )

    section = generate_section(
        "executive_summary", _context(), PROMPT_REGISTRY, client
    )

    assert isinstance(section, ExecutiveSummarySection)
    assert section.document_title == "Reliable Validation Architecture"


def test_generation_enforces_nested_and_value_level_json_schema_constraints() -> None:
    client = RecordingModelClient(
        {
            "document_title": None,
            "section_title": "Executive Summary",
            "paragraphs": ["The architecture isolates validation concerns."],
            "numbered_items": [],
            "used_fact_ids": ["fact-001"],
        }
    )

    with pytest.raises(ValueError, match="document_title"):
        generate_section("executive_summary", _context(), PROMPT_REGISTRY, client)


def test_json_schema_validator_enforces_composition_and_ref_siblings() -> None:
    with pytest.raises(JSONSchemaValidationError, match="at most 3"):
        validate_json_schema(
            {"name": "too long"},
            {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "allOf": [{"maxLength": 3}],
                    }
                },
                "required": ["name"],
                "additionalProperties": False,
            },
        )

    with pytest.raises(JSONSchemaValidationError, match="at least 2"):
        validate_json_schema(
            "x",
            {
                "$defs": {"text": {"type": "string"}},
                "$ref": "#/$defs/text",
                "minLength": 2,
            },
        )


def test_json_schema_validator_fails_closed_on_unknown_assertion_keywords() -> None:
    with pytest.raises(JSONSchemaValidationError, match="unsupported schema keyword"):
        validate_json_schema("value", {"type": "string", "mysteryLimit": 3})


@pytest.mark.parametrize(
    "schema",
    (
        {
            "type": "object",
            "properties": {"x": {"type": "string", "mysteryLimit": 3}},
        },
        {
            "type": "string",
            "$defs": {"bad": {"mysteryLimit": 3}},
        },
        {
            "anyOf": [{"type": "object"}, {"mysteryLimit": 3}],
        },
        {
            "type": "object",
            "additionalProperties": "no",
        },
    ),
)
def test_json_schema_validator_prevalidates_the_entire_schema_graph(
    schema: dict[str, object],
) -> None:
    with pytest.raises(JSONSchemaValidationError):
        validate_json_schema({}, schema)


def test_json_schema_validator_accepts_boolean_composition_branches() -> None:
    validate_json_schema("x", {"anyOf": [False, {"type": "string"}]})


def test_json_schema_const_distinguishes_booleans_from_numbers() -> None:
    with pytest.raises(JSONSchemaValidationError):
        validate_json_schema(True, {"const": 1})


def test_json_schema_unique_items_uses_json_numeric_equality() -> None:
    with pytest.raises(JSONSchemaValidationError):
        validate_json_schema([1, 1.0], {"type": "array", "uniqueItems": True})


def test_json_schema_prevalidates_pattern_properties_regexes() -> None:
    with pytest.raises(JSONSchemaValidationError):
        validate_json_schema(
            {},
            {
                "type": "object",
                "patternProperties": {"[": {"type": "string"}},
            },
        )


def test_background_generation_consumes_both_frozen_background_strategies() -> None:
    background = _strategy().model_copy(
        update={
            "strategy_id": "background_goal.01",
            "source_node": "17666411303150",
            "prompt_instruction": "Use a scenario-to-goal narrative.",
        }
    )
    goals = _strategy().model_copy(
        update={
            "strategy_id": "goal_presentation.01",
            "source_node": "17683822606340",
            "prompt_instruction": "Embed goals in continuous prose.",
        }
    )
    context = _context()
    context.pop("writing_strategy")
    context["strategies"] = WritingStrategySelection(
        background_goal=background,
        goal_presentation=goals,
        technical_solution=_strategy(),
        outcomes=_strategy(),
    )
    client = RecordingModelClient(
        {
            "section_title": "Background and Goals",
            "paragraphs": ["Operational complexity requires bounded validation."],
            "numbered_items": [],
            "used_fact_ids": ["fact-001"],
            "goals": ["Separate validation from deployment."],
            "table": None,
        }
    )

    generate_section("background_goals", context, PROMPT_REGISTRY, client)

    payload = json.loads(client.prompts[0].user)
    assert payload["writing_strategy"] == background.model_dump()
    assert payload["goal_presentation_strategy"] == goals.model_dump()
    assert "strategies" not in payload
    assert "Embed goals in continuous prose." in client.prompts[0].system


def test_background_generation_rejects_untyped_direct_goal_strategy() -> None:
    context = _context()
    context["goal_presentation_strategy"] = "not-a-frozen-strategy"

    with pytest.raises(ValueError, match="WritingStrategy"):
        generate_section(
            "background_goals", context, PROMPT_REGISTRY, RecordingModelClient({})
        )
