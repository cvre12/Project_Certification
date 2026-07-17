from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
import unicodedata

import fitz
from pydantic import BaseModel, ConfigDict, computed_field

from project_report.models.input import ReportRequest, WordBudget
from project_report.report.models import ReportIR, StructuredTable
from project_report.report.validate import (
    ReportValidationContext,
    ValidationIssue,
    validate_visible_text,
)
from project_report.style.models import StyleSpec
from project_report.validation.dates import detect_forbidden_dates
from project_report.validation.pdf_images import (
    PdfImageValidationReport,
    validate_page_rasters,
)
from project_report.validation.pdf_layout import (
    PdfLayoutValidationReport,
    validate_page_blocks,
)
from project_report.writing_strategy.models import WritingStrategySelection


class PdfValidationContext(BaseModel):
    """Frozen content and style authority for validation of one compiled PDF."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    report_validation: ReportValidationContext
    report_ir: ReportIR
    style: StyleSpec

    @property
    def request(self) -> ReportRequest:
        return self.report_validation.request

    @property
    def word_budget(self) -> WordBudget:
        return self.report_validation.word_budget

    @property
    def strategies(self) -> WritingStrategySelection:
        return self.report_validation.strategies


class PdfContentValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    title_occurrences: int = 0
    team_order_ok: bool = False
    role_column_ok: bool = False
    expected_word_count: int = 0
    matched_word_count: int = 0
    issues: tuple[ValidationIssue, ...] = ()

    @computed_field
    @property
    def is_valid(self) -> bool:
        return not self.issues


class PdfValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    content: PdfContentValidationReport
    layout: PdfLayoutValidationReport
    images: PdfImageValidationReport

    @computed_field
    @property
    def issues(self) -> tuple[ValidationIssue, ...]:
        by_key = {
            (issue.code, issue.section_id): issue
            for issue in (*self.content.issues, *self.layout.issues, *self.images.issues)
        }
        return tuple(by_key[key] for key in sorted(by_key))

    @computed_field
    @property
    def error_codes(self) -> tuple[str, ...]:
        return tuple(sorted({issue.code for issue in self.issues}))

    @computed_field
    @property
    def is_valid(self) -> bool:
        return not self.issues

    @property
    def page_size_ok(self) -> bool:
        return self.layout.page_size_ok

    @property
    def blank_page_indexes(self) -> tuple[int, ...]:
        return self.layout.blank_page_indexes


_WORD = re.compile(r"[^\W\d_]+(?:[-'][^\W\d_]+)*|\d+(?:[.,]\d+)*", re.UNICODE)
_SCAFFOLD_TEXT = (
    "RESEARCH REPORT",
    "TECHNICAL WHITEPAPER",
    "ADVISORY REPORT",
    "FEATURE REPORT",
    "SYSTEM DOCUMENTATION",
    "PROJECT PROPOSAL",
    "ANNUAL REVIEW",
    "STRATEGY MEMO",
    "ENGINEERING DOSSIER",
    "PROJECT BRIEF",
    "Context",
    "Team",
    "Solution",
    "Outcomes",
    "Conclusion",
)


def _normalized(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).split())


def _word_count(value: str) -> int:
    return len(_WORD.findall(value))


def _table_values(table: StructuredTable | None) -> list[str]:
    if table is None:
        return []
    return [*table.headers, *(cell for row in table.rows for cell in row)]


def _expected_rendered_values(report: ReportIR) -> tuple[str, ...]:
    values: list[str] = [report.document_title]
    if report.subtitle is not None:
        values.append(report.subtitle)
    values.extend((report.team.organization, report.executive_summary.section_title))
    values.extend(report.executive_summary.paragraphs)
    values.extend((report.background_goals.section_title, *report.background_goals.paragraphs))
    values.extend(report.background_goals.numbered_items)
    values.extend(report.background_goals.goals)
    values.extend(_table_values(report.background_goals.table))
    values.append("Team Composition")
    values.extend(("Name", "Responsibilities"))
    if report.team.role_required:
        values.append("Role")
    for member in report.team.members:
        values.extend((member.full_name, member.responsibilities))
        if report.team.role_required and member.role is not None:
            values.append(member.role)
    values.extend((report.technical_solution.section_title, *report.technical_solution.paragraphs))
    values.extend(report.technical_solution.numbered_items)
    values.extend(report.technical_solution.modules)
    values.extend(_table_values(report.technical_solution.table))
    values.extend((report.outcomes.section_title, *report.outcomes.paragraphs))
    values.extend(report.outcomes.numbered_items)
    values.extend(report.outcomes.outcomes)
    values.extend(_table_values(report.outcomes.table))
    values.extend((report.conclusion.section_title, *report.conclusion.paragraphs))
    values.extend(report.conclusion.numbered_items)
    return tuple(value for value in values if value.strip())


def _occurrences(haystack: str, needle: str) -> int:
    return haystack.casefold().count(_normalized(needle).casefold())


def _team_order_ok(text: str, report: ReportIR) -> bool:
    positions = [text.casefold().find(_normalized(member.full_name).casefold()) for member in report.team.members]
    return all(position >= 0 for position in positions) and positions == sorted(positions)


def _policy_text(text: str, frozen_values: tuple[str, ...] = ()) -> str:
    cleaned = text
    for value in sorted(frozen_values, key=len, reverse=True):
        words = value.split()
        if not words:
            continue
        cleaned = re.sub(
            r"\s+".join(re.escape(word) for word in words),
            " ",
            cleaned,
            flags=re.I,
        )
    for scaffold in _SCAFFOLD_TEXT:
        cleaned = re.sub(
            rf"(?im)^\s*{re.escape(scaffold)}\s*$",
            " ",
            cleaned,
        )
    cleaned = re.sub(r"(?m)^\s*0[1-6]\s*$", " ", cleaned)
    return cleaned


def validate_visible_pdf_text(
    text: str,
    context: PdfValidationContext,
) -> PdfContentValidationReport:
    """Cross-check extracted PDF text against frozen semantic authority."""

    visible = _normalized(text)
    expected = _expected_rendered_values(context.report_ir)
    expected_counts = Counter(_normalized(value).casefold() for value in expected)
    matched_counts = {
        value: min(count, visible.casefold().count(value))
        for value, count in expected_counts.items()
    }
    missing = sorted(value for value, count in expected_counts.items() if matched_counts[value] < count)
    expected_words = sum(_word_count(value) * count for value, count in expected_counts.items())
    matched_words = sum(_word_count(value) * matched_counts[value] for value in expected_counts)
    issues: list[ValidationIssue] = []
    title_occurrences = _occurrences(visible, context.report_ir.document_title)
    if title_occurrences != 1:
        issues.append(
            ValidationIssue(
                code="PDF_TITLE_NOT_UNIQUE",
                message=f"Document title occurs {title_occurrences} times; expected exactly once.",
            )
        )
    section_titles = (
        context.report_ir.executive_summary.section_title,
        context.report_ir.background_goals.section_title,
        "Team Composition",
        context.report_ir.technical_solution.section_title,
        context.report_ir.outcomes.section_title,
        context.report_ir.conclusion.section_title,
    )
    section_title_counts = {
        title: _occurrences(visible, title) for title in section_titles
    }
    if any(count == 0 for count in section_title_counts.values()):
        issues.append(
            ValidationIssue(
                code="PDF_SECTION_TITLE_MISSING",
                message="A required report section title is absent from the PDF.",
            )
        )
    if any(count > 1 for count in section_title_counts.values()):
        issues.append(
            ValidationIssue(
                code="PDF_SECTION_TITLE_NOT_UNIQUE",
                message="A report section title occurs more than once.",
            )
        )
    if missing:
        issues.append(
            ValidationIssue(
                code="PDF_FROZEN_CONTENT_MISSING",
                message=f"Compiled PDF omits or changes {len(missing)} frozen visible values.",
            )
        )
    team_order_ok = _team_order_ok(visible, context.report_ir)
    if not team_order_ok:
        issues.append(
            ValidationIssue(
                code="PDF_TEAM_ORDER_CHANGED",
                message="Compiled team rows do not preserve frozen member order.",
                section_id="team",
            )
        )
    role_column_ok = (
        _occurrences(visible, "Role") >= 1
        if context.report_ir.team.role_required
        else _occurrences(visible, "Role") == 0
    )
    if not role_column_ok:
        issues.append(
            ValidationIssue(
                code=(
                    "PDF_TEAM_ROLE_COLUMN_MISSING"
                    if context.report_ir.team.role_required
                    else "PDF_TEAM_ROLE_COLUMN_UNEXPECTED"
                ),
                message="Compiled team-table role column violates the frozen team contract.",
                section_id="team",
            )
        )
    table_headers = {
        header
        for section in (
            context.report_ir.background_goals,
            context.report_ir.technical_solution,
            context.report_ir.outcomes,
        )
        if section.table is not None
        for header in section.table.headers
    }
    if any(_occurrences(visible, header) == 0 for header in table_headers):
        issues.append(
            ValidationIssue(
                code="PDF_TABLE_HEADER_MISSING",
                message="A frozen structured-table header is absent from the PDF.",
            )
        )
    table_cells = [
        cell
        for section in (
            context.report_ir.background_goals,
            context.report_ir.technical_solution,
            context.report_ir.outcomes,
        )
        if section.table is not None
        for row in section.table.rows
        for cell in row
    ]
    if any(_occurrences(visible, cell) == 0 for cell in table_cells):
        issues.append(
            ValidationIssue(
                code="PDF_TABLE_ROW_MISSING",
                message="A frozen structured-table row value is absent from the PDF.",
            )
        )
    if matched_words != expected_words:
        issues.append(
            ValidationIssue(
                code="PDF_WORD_COUNT_MISMATCH",
                message=f"Matched {matched_words} of {expected_words} frozen visible words.",
            )
        )
    if _occurrences(visible, context.request.organization) == 0:
        issues.append(
            ValidationIssue(
                code="PDF_ORGANIZATION_CHANGED",
                message="The exact frozen primary organization is absent from the PDF.",
            )
        )

    language_exemptions = (
        context.request.name,
        context.request.organization,
        *context.report_validation.allowed_language_exemptions,
        *context.report_validation.allowed_person_names,
        *context.report_validation.allowed_technical_terms,
    )
    policy_text = _policy_text(text, expected)
    policy_issues = validate_visible_text(
        policy_text,
        language_exemptions=language_exemptions,
        output_language=context.request.output_language,
    ).issues
    issues.extend(policy_issues)
    if detect_forbidden_dates(policy_text) and not any(issue.code == "DATE_FORBIDDEN" for issue in issues):
        issues.append(
            ValidationIssue(
                code="DATE_FORBIDDEN",
                message="Dates, times, quarters, and timelines are forbidden.",
            )
        )

    by_key = {(issue.code, issue.section_id): issue for issue in issues}
    return PdfContentValidationReport(
        title_occurrences=title_occurrences,
        team_order_ok=team_order_ok,
        role_column_ok=role_column_ok,
        expected_word_count=expected_words,
        matched_word_count=matched_words,
        issues=tuple(by_key[key] for key in sorted(by_key)),
    )


def _coerce_context(
    context_or_request: PdfValidationContext | ReportRequest,
    report_ir: ReportIR | None,
    style: StyleSpec | None,
    strategies: WritingStrategySelection | None,
    word_budget: WordBudget | None,
) -> PdfValidationContext:
    if isinstance(context_or_request, PdfValidationContext):
        if any(value is not None for value in (report_ir, style, strategies, word_budget)):
            raise TypeError("split validation arguments cannot accompany PdfValidationContext")
        return context_or_request
    if not all(value is not None for value in (report_ir, style, strategies, word_budget)):
        raise TypeError("split validation requires request, report_ir, style, strategies, and word_budget")
    assert report_ir is not None
    assert style is not None
    assert strategies is not None
    assert word_budget is not None
    report_validation = ReportValidationContext(
        request=context_or_request,
        word_budget=word_budget,
        strategies=strategies,
        allowed_person_names=tuple(member.full_name for member in report_ir.team.members),
        allowed_technical_terms=(context_or_request.organization,),
    )
    return PdfValidationContext(
        report_validation=report_validation,
        report_ir=report_ir,
        style=style,
    )


def _empty_report(issue: ValidationIssue) -> PdfValidationReport:
    return PdfValidationReport(
        content=PdfContentValidationReport(issues=(issue,)),
        layout=PdfLayoutValidationReport(page_count=0, page_size_ok=False),
        images=PdfImageValidationReport(),
    )


def validate_pdf(
    path: Path,
    context_or_request: PdfValidationContext | ReportRequest,
    report_ir: ReportIR | None = None,
    style: StyleSpec | None = None,
    strategies: WritingStrategySelection | None = None,
    word_budget: WordBudget | None = None,
) -> PdfValidationReport:
    """Validate content, text/drawing geometry, and raster sanity for one PDF."""

    context = _coerce_context(
        context_or_request,
        report_ir,
        style,
        strategies,
        word_budget,
    )
    try:
        document = fitz.open(Path(path))
    except (fitz.FileDataError, fitz.EmptyFileError, OSError):
        return _empty_report(
            ValidationIssue(
                code="PDF_ZERO_PAGES",
                message="PDF has zero readable pages.",
            )
        )
    with document:
        if document.page_count == 0:
            return _empty_report(
                ValidationIssue(
                    code="PDF_ZERO_PAGES",
                    message="PDF has zero pages.",
                )
            )
        text = "\n".join(page.get_text() for page in document)
        content = validate_visible_pdf_text(text, context)
        layout = validate_page_blocks(document, context.style, context.report_ir)
        images = validate_page_rasters(
            document,
            blank_page_indexes=layout.blank_page_indexes,
        )
    return PdfValidationReport(content=content, layout=layout, images=images)


__all__ = [
    "PdfContentValidationReport",
    "PdfValidationContext",
    "PdfValidationReport",
    "validate_pdf",
    "validate_visible_pdf_text",
]
