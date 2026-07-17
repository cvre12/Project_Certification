from __future__ import annotations

from project_report.report.models import (
    BackgroundGoalsSection,
    ConclusionSection,
    ExecutiveSummarySection,
    OutcomesSection,
    ReportIR,
    TechnicalSolutionSection,
)
from project_report.report.word_count import count_english_words
from project_report.team.build import TeamComposition


def assemble_report_ir(
    *,
    subtitle: str | None,
    executive_summary: ExecutiveSummarySection,
    background_goals: BackgroundGoalsSection,
    team: TeamComposition,
    technical_solution: TechnicalSolutionSection,
    outcomes: OutcomesSection,
    conclusion: ConclusionSection | None = None,
    conclusion_word_target: int | None = None,
) -> ReportIR:
    """Assemble one ReportIR and derive the conclusion when no model output exists."""

    resolved_conclusion = conclusion or derive_conclusion_section(
        executive_summary=executive_summary,
        background_goals=background_goals,
        technical_solution=technical_solution,
        outcomes=outcomes,
        word_target=conclusion_word_target,
    )
    return ReportIR(
        document_title=executive_summary.document_title,
        subtitle=subtitle,
        executive_summary=executive_summary,
        background_goals=background_goals,
        team=team,
        technical_solution=technical_solution,
        outcomes=outcomes,
        conclusion=resolved_conclusion,
    )


def derive_conclusion_section(
    *,
    executive_summary: ExecutiveSummarySection,
    background_goals: BackgroundGoalsSection,
    technical_solution: TechnicalSolutionSection,
    outcomes: OutcomesSection,
    word_target: int | None = None,
) -> ConclusionSection:
    """Derive a deterministic conclusion from frozen earlier sections only.

    This closes the legacy Dify LLM17 dependency. The output is composed from
    already validated report sentences and items, so no new organizations,
    dates, quantities, or unsupported facts are introduced during fallback.
    """

    paragraph_candidates = _deduplicated(
        (
            *outcomes.paragraphs,
            *technical_solution.paragraphs,
            *background_goals.paragraphs,
            *executive_summary.paragraphs,
        )
    )
    item_candidates = _deduplicated(
        (
            *outcomes.outcomes,
            *technical_solution.modules,
            *background_goals.goals,
            *outcomes.numbered_items,
            *technical_solution.numbered_items,
            *background_goals.numbered_items,
            *executive_summary.numbered_items,
        )
    )
    target = max(0, word_target or 0)
    selected_paragraphs = _select_visible_strings(
        paragraph_candidates,
        target=target,
        minimum_items=1,
        minimum_share=0.6,
    )
    remaining_target = max(
        0,
        target - sum(count_english_words(value) for value in selected_paragraphs),
    )
    selected_items = _select_visible_strings(
        item_candidates,
        target=remaining_target,
        minimum_items=0,
        minimum_share=0.25,
    )
    used_fact_ids = _ordered_union(
        outcomes.used_fact_ids,
        technical_solution.used_fact_ids,
        background_goals.used_fact_ids,
        executive_summary.used_fact_ids,
    )
    return ConclusionSection(
        section_title="Conclusion and Outlook",
        paragraphs=selected_paragraphs,
        numbered_items=selected_items,
        used_fact_ids=used_fact_ids,
    )


def _select_visible_strings(
    values: tuple[str, ...],
    *,
    target: int,
    minimum_items: int,
    minimum_share: float,
) -> tuple[str, ...]:
    if not values:
        return ()
    if target <= 0:
        return values[: max(1, minimum_items)]
    threshold = max(1, int(target * minimum_share))
    selected: list[str] = []
    total = 0
    for value in values:
        selected.append(value)
        total += count_english_words(value)
        if len(selected) >= minimum_items and total >= threshold:
            break
    return tuple(selected)


def _deduplicated(values: tuple[str, ...]) -> tuple[str, ...]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        stripped = value.strip()
        if not stripped or stripped in seen:
            continue
        seen.add(stripped)
        ordered.append(stripped)
    return tuple(ordered)


def _ordered_union(*groups: tuple[str, ...]) -> tuple[str, ...]:
    seen: set[str] = set()
    merged: list[str] = []
    for group in groups:
        for value in group:
            if value in seen:
                continue
            seen.add(value)
            merged.append(value)
    return tuple(merged)


__all__ = ["assemble_report_ir", "derive_conclusion_section"]
