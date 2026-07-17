import json
from pathlib import Path
from xml.etree import ElementTree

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


@pytest.mark.parametrize(
    "forbidden_name",
    ["style_json", "visual_style", "body_column_mode", "html", "css"],
)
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


@pytest.mark.parametrize(
    ("prompt_id", "expected_rules"),
    [
        (
            "report.title_summary.v1",
            (
                "Do not begin the title with Development or Advice.",
                "Do not use next generation or Project Report anywhere in the title.",
                "Do not repeat or closely mirror any paper title",
            ),
        ),
        (
            "report.conclusion.v1",
            (
                "without requiring a separate legacy LLM17 runtime dependency",
                "treat this prompt as the schema and policy reference only",
            ),
        ),
    ],
)
def test_migrated_title_and_conclusion_prompts_are_xml_and_preserve_task_rules(
    prompt_id: str,
    expected_rules: tuple[str, ...],
) -> None:
    prompt = compose_prompt(prompt_id, sample_variables())
    task_file = PROMPT_REGISTRY[prompt_id].task_file
    task_xml = (
        Path(__file__).resolve().parents[2] / "assets" / "prompts" / task_file
    ).read_text(encoding="utf-8")
    root = ElementTree.fromstring(task_xml)

    assert root.tag == "project_report_task"
    for expected_rule in expected_rules:
        assert expected_rule in task_xml
        assert expected_rule in prompt.system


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


def test_prompt_composer_rejects_structured_presentation_control_mapping() -> None:
    variables = sample_variables()
    variables["writing_strategy"] = {
        "palette": "blue",
        "font": "Arial",
        "page_layout": "two columns",
        "columns": 2,
        "margin": "narrow",
        "spacing": "compact",
    }

    with pytest.raises(PromptVariableError) as exc_info:
        compose_prompt("report.technical_solution.v1", variables)

    assert str(exc_info.value) == (
        "unsupported writing_strategy fields: "
        "['columns', 'font', 'margin', 'page_layout', 'palette', 'spacing']"
    )


def test_prompt_composer_rejects_nested_writing_strategy_mapping_keys() -> None:
    variables = sample_variables()
    variables["writing_strategy"] = {
        "strategy_id": "technical.problem_solution.v1",
        "source_node": "17683823302440",
        "source_index": 1,
        "prompt_instruction": {
            "controls": {
                "pageLayout": "two columns",
                "color-scheme": "blue",
            }
        },
        "table_mode": "required",
        "table_count": 1,
        "numbering_mode": "forbidden",
        "structure_family": "problem_solution",
    }

    with pytest.raises(PromptVariableError) as exc_info:
        compose_prompt("report.outcomes_impact.v1", variables)

    assert str(exc_info.value) == (
        "unsupported writing_strategy fields: "
        "['prompt_instruction.controls', "
        "'prompt_instruction.controls.color_scheme', "
        "'prompt_instruction.controls.page_layout']"
    )


@pytest.mark.parametrize(
    ("control_key", "canonical_name"),
    [
        ("typography", "typography"),
        ("color", "color"),
        ("page", "page"),
        ("PageLayout", "page_layout"),
        ("layout", "layout"),
        ("column", "column"),
        ("titleStyle", "title_style"),
        ("cover-style", "cover_style"),
        ("section style", "section_style"),
        ("table_style", "table_style"),
        ("listStyle", "list_style"),
        ("bodyColumnMode", "body_column_mode"),
        ("styleJSON", "style_json"),
        ("visualStyle", "visual_style"),
        ("HTML", "html"),
        ("CSS", "css"),
    ],
)
def test_prompt_composer_rejects_extra_writing_strategy_fields(
    control_key: str,
    canonical_name: str,
) -> None:
    variables = sample_variables()
    variables["writing_strategy"] = {control_key: "controlled value"}

    with pytest.raises(PromptVariableError, match=canonical_name):
        compose_prompt("report.background_goals.v1", variables)


def test_prompt_composer_rejects_all_extra_writing_strategy_style_fields() -> None:
    variables = sample_variables()
    variables["writing_strategy"] = {
        "strategy_id": "technical.problem_solution.v1",
        "source_node": "17683823302440",
        "source_index": 1,
        "prompt_instruction": "Use a problem-to-solution narrative.",
        "table_mode": "required",
        "table_count": 1,
        "numbering_mode": "forbidden",
        "structure_family": "problem_solution",
        "accent": "blue",
        "background": "white",
        "border": "thin",
        "padding": "compact",
        "alignment": "left",
        "typstLayout": "two columns",
    }

    with pytest.raises(PromptVariableError) as exc_info:
        compose_prompt("report.technical_solution.v1", variables)

    assert str(exc_info.value) == (
        "unsupported writing_strategy fields: "
        "['accent', 'alignment', 'background', 'border', 'padding', 'typst_layout']"
    )


def test_prompt_composer_rejects_non_string_non_mapping_writing_strategy() -> None:
    variables = sample_variables()
    variables["writing_strategy"] = ["problem", "solution"]

    with pytest.raises(
        PromptVariableError, match="writing_strategy must be a string or mapping"
    ):
        compose_prompt("report.technical_solution.v1", variables)


def test_content_mappings_preserve_collision_prone_technical_keys() -> None:
    variables = sample_variables()
    variables["technical_facts"] = [
        {
            "database_column": "voltage_reading",
            "memory_page_size": "4096 bytes",
            "graph_layout_algorithm": "force-directed traversal",
            "color_sensor_calibration": "spectral response adjustment",
            "sequence_alignment": "dynamic programming comparison",
        }
    ]
    variables["business_context"] = {
        "company_name": "Northstar Grid Systems",
        "border_gateway": "edge protocol gateway",
        "background_processing": "asynchronous computation",
        "margin_calculation": "operating reserve calculation",
    }
    variables["team"] = [
        {
            "name": "Avery Calder",
            "spacing_measurement": "sensor-distance measurement",
        }
    ]
    variables["operational_context"] = {
        "database_column": "supported extra context"
    }

    prompt = compose_prompt("report.technical_solution.v1", variables)

    for supported_value in (
        "voltage_reading",
        "4096 bytes",
        "force-directed traversal",
        "spectral response adjustment",
        "dynamic programming comparison",
        "edge protocol gateway",
        "asynchronous computation",
        "operating reserve calculation",
        "sensor-distance measurement",
        "supported extra context",
    ):
        assert supported_value in f"{prompt.system}\n{prompt.user}"


def test_presentation_key_validation_preserves_content_strategy_fields() -> None:
    variables = sample_variables()
    variables["writing_strategy"] = {
        "strategy_id": "technical.problem_solution.v1",
        "source_node": "17683823302440",
        "source_index": 1,
        "prompt_instruction": "Use a problem-to-solution narrative.",
        "table_mode": "required",
        "table_count": 1,
        "numbering_mode": "forbidden",
        "structure_family": "problem_solution",
    }

    prompt = compose_prompt("report.technical_solution.v1", variables)

    assert "technical.problem_solution.v1" in prompt.system
    assert "problem-to-solution narrative" in prompt.system


def test_ordinary_typst_html_and_css_technical_mentions_are_accepted() -> None:
    variables = sample_variables()
    variables["technical_facts"] = [
        {
            "statement": (
                "Use HTML parsing, CSS tokenization, and Typst syntax analysis to "
                "validate technical input languages."
            )
        }
    ]

    prompt = compose_prompt("report.technical_solution.v1", variables)

    assert "Use HTML parsing, CSS tokenization, and Typst syntax analysis" in prompt.system


@pytest.mark.parametrize(
    ("leaking_value", "canonical_name"),
    [
        ("<section>Rendered report body</section>", "html"),
        ("color: red; margin: 1in", "css"),
        ("Render the final report with Typst.", "typst"),
        ("Apply an Arial font, wide margins, and two columns.", "visual_style"),
    ],
)
def test_actual_rendering_payloads_and_instructions_are_rejected(
    leaking_value: str,
    canonical_name: str,
) -> None:
    variables = sample_variables()
    variables["business_context"] = {
        "company_name": "Northstar Grid Systems",
        "description": leaking_value,
    }

    with pytest.raises(PromptVariableError, match=canonical_name):
        compose_prompt("report.background_goals.v1", variables)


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
