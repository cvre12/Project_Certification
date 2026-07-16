from pathlib import Path

import pytest
from pydantic import ValidationError

from project_report.models.input import ReportRequest, WordBudget
from project_report.report.models import (
    BackgroundGoalsSection,
    ConclusionSection,
    ExecutiveSummarySection,
    OutcomesSection,
    ReportIR,
    StructuredTable,
    TechnicalSolutionSection,
)
from project_report.report.validate import (
    ReportValidationContext,
    validate_report_ir,
    validate_section,
    validate_visible_text,
)
from project_report.report.word_count import (
    count_english_words,
    count_report_words,
    count_section_words,
    count_team_words,
)
from project_report.team.build import TeamComposition, TeamMember
from project_report.writing_strategy.models import (
    WritingStrategy,
    WritingStrategySelection,
)


def _strategy(
    *,
    strategy_id: str = "technical_solution_001",
    table_mode: str = "forbidden",
    table_count: int = 0,
    numbering_mode: str = "forbidden",
) -> WritingStrategy:
    return WritingStrategy(
        strategy_id=strategy_id,
        source_node="17683823302440",
        source_index=1,
        prompt_instruction="Use a continuous technical flow.",
        table_mode=table_mode,
        table_count=table_count,
        numbering_mode=numbering_mode,
        structure_family="continuous_flow",
    )


def _request(organization: str = "Northbridge Systems") -> ReportRequest:
    return ReportRequest(
        name="Iris Vale",
        organization=organization,
        position="Research Lead",
        work_content="Applied research and system validation.",
        team_position=1,
        total_words=120,
        pdf_path=Path("paper.pdf"),
    )


def _team(organization: str = "Northbridge Systems") -> TeamComposition:
    return TeamComposition(
        organization=organization,
        role_required=True,
        members=(
            TeamMember(
                full_name="Iris Vale",
                organization=organization,
                role="Research Lead",
                responsibilities="Applied research and system validation.",
            ),
        ),
    )


def _report(organization: str = "Northbridge Systems") -> ReportIR:
    return ReportIR(
        document_title="Reliable Validation Architecture",
        subtitle=None,
        executive_summary=ExecutiveSummarySection(
            section_title="Executive Summary",
            paragraphs=(f"{organization} applies a reliable validation architecture.",),
        ),
        background_goals=BackgroundGoalsSection(
            section_title="Background and Goals",
            paragraphs=("Operational complexity requires controlled validation.",),
            goals=("Separate validation concerns from deployment concerns.",),
        ),
        team=_team(organization),
        technical_solution=TechnicalSolutionSection(
            section_title="Technical Solution",
            paragraphs=("The system isolates validation from deployment.",),
            modules=("Validation Layer",),
            table=None,
        ),
        outcomes=OutcomesSection(
            section_title="Outcomes",
            paragraphs=("The architecture supports repeatable operational review.",),
            outcomes=("Clearer validation boundaries",),
            table=None,
        ),
        conclusion=ConclusionSection(
            section_title="Conclusion",
            paragraphs=("The bounded architecture supports responsible reuse.",),
        ),
    )


def _context(organization: str = "Northbridge Systems") -> ReportValidationContext:
    strategy = _strategy()
    return ReportValidationContext(
        request=_request(organization),
        word_budget=WordBudget(
            total=120,
            executive_summary=20,
            background_goals=30,
            team=10,
            technical_solution=30,
            outcomes=20,
            conclusion=10,
        ),
        strategies=WritingStrategySelection(
            background_goal=strategy,
            goal_presentation=strategy,
            technical_solution=strategy,
            outcomes=strategy,
        ),
        allowed_fact_ids=frozenset({"fact-001"}),
        allowed_quantitative_claims=("12 percent",),
    )


@pytest.fixture()
def sample_table() -> StructuredTable:
    return StructuredTable(
        headers=("Module", "Purpose"),
        rows=(("Validation Layer", "Isolate checks"),),
    )


def test_report_ir_is_frozen_and_contains_no_presentation_fields() -> None:
    report = _report()
    forbidden = {
        "palette",
        "font",
        "page_layout",
        "columns",
        "margins",
        "typst",
        "html",
        "css",
    }

    assert forbidden.isdisjoint(ReportIR.model_fields)
    assert forbidden.isdisjoint(TechnicalSolutionSection.model_fields)
    with pytest.raises(ValidationError):
        report.document_title = "Changed"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        TechnicalSolutionSection(
            section_title="Technical Solution",
            paragraphs=("Bounded content.",),
            modules=("Validation",),
            table=None,
            palette="blue",
        )


def test_reused_team_models_reject_presentation_fields_transitively() -> None:
    with pytest.raises(ValidationError):
        TeamComposition.model_validate(
            {
                "organization": "Northbridge Systems",
                "role_required": False,
                "members": [],
                "palette": "blue",
            }
        )


def test_structured_table_rejects_rows_with_wrong_width() -> None:
    with pytest.raises(ValidationError, match="same number of cells"):
        StructuredTable(headers=("A", "B"), rows=(("only one",),))


def test_forbidden_table_is_rejected(sample_table: StructuredTable) -> None:
    section = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("The system isolates validation from deployment.",),
        modules=("Validation Layer",),
        table=sample_table,
    )

    result = validate_section(section, strategy=_strategy(), word_target=8)

    assert "TABLE_FORBIDDEN" in result.error_codes


def test_required_table_and_numbering_are_enforced() -> None:
    section = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("Validation remains bounded and reviewable.",),
        modules=("Validation Layer",),
        table=None,
    )
    strategy = _strategy(
        table_mode="required",
        table_count=1,
        numbering_mode="required",
    )

    result = validate_section(section, strategy=strategy, word_target=7)

    assert {"TABLE_REQUIRED", "NUMBERING_REQUIRED"} <= set(result.error_codes)


def test_forbidden_numbering_is_rejected() -> None:
    section = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("Validation remains bounded and reviewable.",),
        modules=("Validation Layer",),
        numbered_items=("Inspect the input", "Verify the result"),
        table=None,
    )

    result = validate_section(section, strategy=_strategy(), word_target=12)

    assert "NUMBERING_FORBIDDEN" in result.error_codes


def test_numbering_cannot_be_hidden_inside_paragraph_text() -> None:
    section = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("1. Inspect the input boundary before validation.",),
        modules=("Validation Layer",),
        table=None,
    )

    result = validate_section(section, strategy=_strategy(), word_target=9)

    assert "NUMBERING_FORBIDDEN" in result.error_codes


@pytest.mark.parametrize(
    "paragraph",
    (
        "Introductory narrative.\n1. Hidden numbered step.",
        "Introductory narrative.\na) Hidden lettered step.",
        "Introductory narrative.\n(1) Hidden parenthesized step.",
    ),
)
def test_numbering_detection_covers_common_multiline_forms(paragraph: str) -> None:
    section = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=(paragraph,),
        modules=("Validation Layer",),
        table=None,
    )

    result = validate_section(section, strategy=_strategy(), word_target=12)

    assert "NUMBERING_FORBIDDEN" in result.error_codes


def test_word_target_uses_exact_five_percent_tolerance() -> None:
    within = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("word " * 95,),
        modules=(),
        table=None,
    )
    below = within.model_copy(update={"paragraphs": ("word " * 94,)})
    above = within.model_copy(update={"paragraphs": ("word " * 106,)})

    assert "WORD_COUNT_LOW" not in validate_section(
        within, strategy=_strategy(), word_target=100
    ).error_codes
    assert "WORD_COUNT_LOW" in validate_section(
        below, strategy=_strategy(), word_target=100
    ).error_codes
    assert "WORD_COUNT_HIGH" in validate_section(
        above, strategy=_strategy(), word_target=100
    ).error_codes


def test_word_count_handles_contractions_hyphens_and_structured_content(
    sample_table: StructuredTable,
) -> None:
    assert count_english_words("A human-authored report doesn't pad results.") == 6
    section = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("A bounded method works.",),
        modules=("Validation Layer",),
        numbered_items=("Review output",),
        table=sample_table,
    )

    assert count_section_words(section) == 14


def test_report_word_count_includes_team_body_without_metadata_duplication() -> None:
    report = _report()

    assert count_team_words(report.team) == 9
    assert count_report_words(report) == sum(
        count_section_words(section)
        for section in (
            report.executive_summary,
            report.background_goals,
            report.technical_solution,
            report.outcomes,
            report.conclusion,
        )
    ) + count_team_words(report.team)


def test_company_name_must_match_exactly() -> None:
    result = validate_report_ir(_report("Northbridge System"), context=_context())

    assert "ORGANIZATION_NAME_CHANGED" in result.error_codes


def test_company_name_variant_in_visible_text_is_rejected_even_when_team_is_exact() -> None:
    report = _report().model_copy(
        update={
            "executive_summary": ExecutiveSummarySection(
                section_title="Executive Summary",
                paragraphs=("Northbridge System applies a validation architecture.",),
            )
        }
    )

    result = validate_report_ir(report, context=_context())

    assert "ORGANIZATION_NAME_CHANGED" in result.error_codes


@pytest.mark.parametrize(
    "sentence",
    (
        "The provider is Northbridge Systems.",
        "Northbridge Systems' validation architecture is bounded.",
    ),
)
def test_exact_company_name_allows_sentence_punctuation_and_possessive_use(
    sentence: str,
) -> None:
    report = _report().model_copy(
        update={
            "executive_summary": ExecutiveSummarySection(
                section_title="Executive Summary",
                paragraphs=(sentence,),
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" not in validate_report_ir(
        report, context=_context()
    ).error_codes


def test_short_company_name_prefix_is_still_locked() -> None:
    report = _report("IBM Research").model_copy(
        update={
            "executive_summary": ExecutiveSummarySection(
                section_title="Executive Summary",
                paragraphs=("IBM Labs applies a validation architecture.",),
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report, context=_context("IBM Research")
    ).error_codes


def test_additional_organization_is_rejected() -> None:
    report = _report().model_copy(
        update={
            "outcomes": _report().outcomes.model_copy(
                update={"paragraphs": ("Acme Corporation supplies the result.",)}
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report, context=_context()
    ).error_codes


@pytest.mark.parametrize(
    "technical_text",
    (
        "Control Systems isolate validation faults.",
        "The Validation Group reviews output.",
        "The Laboratory Systems remain bounded.",
    ),
)
def test_organization_detection_avoids_technical_suffix_false_positives(
    technical_text: str,
) -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": (technical_text,)}
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" not in validate_report_ir(
        report, context=_context()
    ).error_codes


def test_report_rejects_dates_and_chinese() -> None:
    result = validate_visible_text("Updated in June 2025. 项目完成。")

    assert {"DATE_FORBIDDEN", "CHINESE_FORBIDDEN"} <= set(result.error_codes)


@pytest.mark.parametrize("character", ("𠀀", "〇"))
def test_chinese_detection_covers_supplementary_ideographs(character: str) -> None:
    assert "CHINESE_FORBIDDEN" in validate_visible_text(character).error_codes


@pytest.mark.parametrize(
    "ordinary_text",
    (
        "The May controller validates permission before execution.",
        "The June valve isolates the pressure boundary.",
        "The spring mechanism absorbs transient movement.",
        "Q1 is the internal name of the quality gate.",
    ),
)
def test_date_detection_avoids_common_technical_false_positives(
    ordinary_text: str,
) -> None:
    assert "DATE_FORBIDDEN" not in validate_visible_text(ordinary_text).error_codes


def test_report_rejects_unallowed_fact_ids_and_quantities() -> None:
    report = _report().model_copy(
        update={
            "technical_solution": TechnicalSolutionSection(
                section_title="Technical Solution",
                paragraphs=("The unsupported result improves throughput by 73 percent.",),
                modules=("Validation Layer",),
                table=None,
                used_fact_ids=("fact-999",),
            )
        }
    )

    result = validate_report_ir(report, context=_context())

    assert {"FACT_ID_NOT_ALLOWED", "QUANTIFICATION_NOT_ALLOWED"} <= set(
        result.error_codes
    )


def test_quantitative_allowlist_uses_exact_number_tokens_not_substrings() -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": ("The supported ratio is 20 percent.",)}
            )
        }
    )
    context = _context().model_copy(
        update={"allowed_quantitative_claims": ("120 percent",)}
    )

    assert "QUANTIFICATION_NOT_ALLOWED" in validate_report_ir(
        report, context=context
    ).error_codes


def test_validation_error_codes_are_stable_and_deduplicated() -> None:
    result = validate_visible_text("June 2025 and June 2025. 项目。项目。")

    assert result.error_codes == ("CHINESE_FORBIDDEN", "DATE_FORBIDDEN")


def test_goal_presentation_table_does_not_conflict_with_background_narrative_mode(
    sample_table: StructuredTable,
) -> None:
    goal_strategy = _strategy(
        strategy_id="goal_presentation.02",
        table_mode="required",
        table_count=1,
    )
    context = _context().model_copy(
        update={
            "strategies": _context().strategies.model_copy(
                update={"goal_presentation": goal_strategy}
            )
        }
    )
    report = _report().model_copy(
        update={
            "background_goals": _report().background_goals.model_copy(
                update={"table": sample_table}
            )
        }
    )

    result = validate_report_ir(report, context=context)
    background_issues = {
        issue.code for issue in result.issues if issue.section_id == "background_goals"
    }

    assert "TABLE_FORBIDDEN" not in background_issues
    assert "TABLE_REQUIRED" not in background_issues
