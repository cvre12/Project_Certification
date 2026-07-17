from project_report.report.assemble import (
    assemble_report_ir,
    derive_conclusion_section,
)
from project_report.report.models import (
    BackgroundGoalsSection,
    ConclusionSection,
    ExecutiveSummarySection,
    OutcomesSection,
    TechnicalSolutionSection,
)
from project_report.team.build import TeamComposition, TeamMember


def _team() -> TeamComposition:
    return TeamComposition(
        organization="Northbridge Systems",
        role_required=True,
        members=(
            TeamMember(
                full_name="Iris Vale",
                organization="Northbridge Systems",
                role="Research Lead",
                responsibilities="Applied research and system validation.",
            ),
        ),
    )


def _sections() -> tuple[
    ExecutiveSummarySection,
    BackgroundGoalsSection,
    TechnicalSolutionSection,
    OutcomesSection,
]:
    return (
        ExecutiveSummarySection(
            document_title="Reliable Validation Architecture",
            section_title="Executive Summary",
            paragraphs=(
                "Northbridge Systems applies a reliable validation architecture for controlled operational review.",
                "The project aligns technical validation with organizational delivery needs.",
            ),
            numbered_items=("Validation remains bounded by approved evidence.",),
            used_fact_ids=("fact-001",),
        ),
        BackgroundGoalsSection(
            section_title="Background and Goals",
            paragraphs=(
                "Operational complexity requires a controlled validation boundary.",
            ),
            numbered_items=(),
            goals=(
                "Separate validation concerns from deployment concerns.",
            ),
            used_fact_ids=("fact-002",),
            table=None,
        ),
        TechnicalSolutionSection(
            section_title="Technical Solution",
            paragraphs=(
                "The system isolates validation from deployment through a stable review layer.",
            ),
            numbered_items=(),
            modules=("Validation Layer",),
            used_fact_ids=("fact-003",),
            table=None,
        ),
        OutcomesSection(
            section_title="Outcomes",
            paragraphs=(
                "The architecture supports repeatable operational review and reusable validation practice.",
            ),
            numbered_items=(),
            outcomes=("Clearer validation boundaries",),
            used_fact_ids=("fact-004",),
            table=None,
        ),
    )


def test_assemble_report_ir_uses_executive_summary_title_and_derived_conclusion() -> None:
    executive_summary, background_goals, technical_solution, outcomes = _sections()

    report = assemble_report_ir(
        subtitle=None,
        executive_summary=executive_summary,
        background_goals=background_goals,
        team=_team(),
        technical_solution=technical_solution,
        outcomes=outcomes,
        conclusion=None,
        conclusion_word_target=30,
    )

    assert report.document_title == "Reliable Validation Architecture"
    assert report.executive_summary.document_title == report.document_title
    assert report.conclusion.section_title == "Conclusion and Outlook"
    assert report.conclusion.paragraphs[0] == outcomes.paragraphs[0]
    assert report.conclusion.numbered_items == (
        "Clearer validation boundaries",
    )
    assert report.conclusion.used_fact_ids == (
        "fact-004",
        "fact-003",
        "fact-002",
        "fact-001",
    )


def test_assemble_report_ir_preserves_explicit_conclusion_without_derivation() -> None:
    executive_summary, background_goals, technical_solution, outcomes = _sections()
    explicit = ConclusionSection(
        section_title="Conclusion",
        paragraphs=("The bounded architecture supports responsible reuse.",),
        numbered_items=(),
        used_fact_ids=("fact-999",),
    )

    report = assemble_report_ir(
        subtitle="Program scope",
        executive_summary=executive_summary,
        background_goals=background_goals,
        team=_team(),
        technical_solution=technical_solution,
        outcomes=outcomes,
        conclusion=explicit,
    )

    assert report.subtitle == "Program scope"
    assert report.conclusion == explicit


def test_derive_conclusion_section_deduplicates_visible_strings() -> None:
    executive_summary, background_goals, technical_solution, outcomes = _sections()
    outcomes = outcomes.model_copy(
        update={
            "paragraphs": (
                technical_solution.paragraphs[0],
                technical_solution.paragraphs[0],
            ),
            "outcomes": ("Validation Layer", "Validation Layer"),
        }
    )

    derived = derive_conclusion_section(
        executive_summary=executive_summary,
        background_goals=background_goals,
        technical_solution=technical_solution,
        outcomes=outcomes,
        word_target=10,
    )

    assert derived.paragraphs == (technical_solution.paragraphs[0],)
    assert derived.numbered_items == ("Validation Layer",)
