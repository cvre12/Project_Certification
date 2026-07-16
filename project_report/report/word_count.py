from __future__ import annotations

import re
from collections.abc import Iterable

from project_report.report.models import BaseSection, ReportIR, StructuredTable
from project_report.team.build import TeamComposition


_ENGLISH_WORD = re.compile(r"[A-Za-z]+(?:[\N{RIGHT SINGLE QUOTATION MARK}'-][A-Za-z]+)*")


def count_english_words(text: str) -> int:
    """Count English lexical words, keeping contractions and compounds intact."""

    return len(_ENGLISH_WORD.findall(text))


def iter_section_body_text(section: BaseSection) -> Iterable[str]:
    """Yield budgeted visible body text while excluding headings and fact IDs."""

    yield from section.paragraphs
    yield from section.numbered_items
    for field_name in ("goals", "modules", "outcomes"):
        values = getattr(section, field_name, ())
        yield from values
    table = getattr(section, "table", None)
    if isinstance(table, StructuredTable):
        yield from table.headers
        for row in table.rows:
            yield from row


def count_section_words(section: BaseSection) -> int:
    """Count all budgeted English words in one semantic section body."""

    return sum(count_english_words(text) for text in iter_section_body_text(section))


def count_team_words(team: TeamComposition) -> int:
    """Count the visible Name/Role/Responsibilities team-table body."""

    total = 0
    for member in team.members:
        total += count_english_words(member.full_name)
        if member.role is not None:
            total += count_english_words(member.role)
        total += count_english_words(member.responsibilities)
    return total


def count_report_words(report: ReportIR) -> int:
    """Count the exact budgeted body across all six allocation categories."""

    return sum(
        count_section_words(section)
        for section in (
            report.executive_summary,
            report.background_goals,
            report.technical_solution,
            report.outcomes,
            report.conclusion,
        )
    ) + count_team_words(report.team)


__all__ = [
    "count_english_words",
    "count_report_words",
    "count_section_words",
    "count_team_words",
    "iter_section_body_text",
]
