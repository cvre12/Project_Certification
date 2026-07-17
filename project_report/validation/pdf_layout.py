from __future__ import annotations

from collections.abc import Iterable

import fitz
from pydantic import BaseModel, ConfigDict, computed_field

from project_report.report.models import ReportIR, StructuredTable
from project_report.report.validate import ValidationIssue
from project_report.style.models import StyleSpec


POINTS_PER_MM = 72 / 25.4
A4_WIDTH = 210 * POINTS_PER_MM
A4_HEIGHT = 297 * POINTS_PER_MM


class PdfLayoutValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    page_count: int
    page_size_ok: bool
    blank_page_indexes: tuple[int, ...] = ()
    two_column_reading_order_ok: bool = True
    wide_tables_ok: bool = True
    issues: tuple[ValidationIssue, ...] = ()

    @computed_field
    @property
    def is_valid(self) -> bool:
        return not self.issues


def _text_blocks(page: fitz.Page) -> tuple[tuple[fitz.Rect, str], ...]:
    blocks: list[tuple[fitz.Rect, str]] = []
    for block in page.get_text("blocks", sort=False):
        if len(block) < 7 or int(block[6]) != 0:
            continue
        text = " ".join(str(block[4]).split())
        if text:
            blocks.append((fitz.Rect(block[:4]), text))
    return tuple(blocks)


def _page_is_blank(page: fitz.Page, blocks: tuple[tuple[fitz.Rect, str], ...]) -> bool:
    if blocks:
        return False
    if page.get_images(full=True) or page.get_drawings():
        return False
    return True


def _intersection_ratio(left: fitz.Rect, right: fitz.Rect) -> float:
    intersection = left & right
    if intersection.is_empty:
        return 0.0
    smaller = min(max(left.get_area(), 0.01), max(right.get_area(), 0.01))
    return intersection.get_area() / smaller


def _table_headers(report: ReportIR) -> tuple[tuple[str, ...], ...]:
    headers: list[tuple[str, ...]] = []
    for section in (report.background_goals, report.technical_solution, report.outcomes):
        table: StructuredTable | None = section.table
        if table is not None and table.headers not in headers:
            headers.append(table.headers)
    team_headers = (
        ("Name", "Role", "Responsibilities")
        if report.team.role_required
        else ("Name", "Responsibilities")
    )
    headers.append(team_headers)
    return tuple(headers)


def _header_is_wide(
    document: fitz.Document,
    headers: tuple[str, ...],
    content_width: float,
) -> bool:
    for page in document:
        occurrences = [page.search_for(header) for header in headers]
        if any(not rects for rects in occurrences):
            continue
        for first in occurrences[0]:
            row = [first]
            for rects in occurrences[1:]:
                aligned = min(rects, key=lambda rect: abs(rect.y0 - first.y0))
                if abs(aligned.y0 - first.y0) > 10:
                    break
                row.append(aligned)
            if len(row) == len(headers):
                union = fitz.Rect(row[0])
                for rect in row[1:]:
                    union.include_rect(rect)
                single_column_width = (content_width - (8 * POINTS_PER_MM)) / 2
                drawing_widths = [
                    drawing["rect"].width
                    for drawing in page.get_drawings()
                    if drawing["rect"].width > drawing["rect"].height
                    and first.y0 - 8 <= drawing["rect"].y0 <= first.y1 + 8
                ]
                if max((union.width, *drawing_widths), default=0) > single_column_width + 2:
                    return True
    return False


def _has_column_reversal(
    blocks: Iterable[tuple[fitz.Rect, str]],
    *,
    left_edge: float,
    right_edge: float,
    midpoint: float,
) -> bool:
    previous_side: str | None = None
    for rect, _ in blocks:
        if rect.width >= (right_edge - left_edge) * 0.72:
            previous_side = None
            continue
        if rect.x1 <= midpoint - 4:
            side = "left"
        elif rect.x0 >= midpoint + 4:
            side = "right"
        else:
            continue
        if previous_side == "right" and side == "left":
            return True
        previous_side = side
    return False


def validate_page_blocks(
    document: fitz.Document,
    style: StyleSpec,
    report_ir: ReportIR,
) -> PdfLayoutValidationReport:
    """Validate PDF text/drawing geometry independently of raster appearance."""

    margin = float(style.page_side_margin.removesuffix("mm")) * POINTS_PER_MM
    issues: list[ValidationIssue] = []
    blank_pages: list[int] = []
    page_size_ok = True
    column_order_ok = True
    title_rects: list[tuple[int, fitz.Rect]] = []
    all_blocks: list[tuple[int, fitz.Rect, str]] = []

    for page_index, page in enumerate(document):
        if abs(page.rect.width - A4_WIDTH) > 0.5 or abs(page.rect.height - A4_HEIGHT) > 0.5:
            page_size_ok = False
        blocks = _text_blocks(page)
        if _page_is_blank(page, blocks):
            blank_pages.append(page_index)
        for drawing in page.get_drawings():
            drawing_rect = drawing["rect"]
            if not page.rect.contains(drawing_rect):
                issues.append(
                    ValidationIssue(
                        code="PDF_DRAWING_OUT_OF_PAGE",
                        message=f"Page {page_index} contains out-of-page drawing geometry.",
                    )
                )
        for rect, text in blocks:
            all_blocks.append((page_index, rect, text))
            if not page.rect.contains(rect):
                issues.append(
                    ValidationIssue(
                        code="PDF_BLOCK_OUT_OF_PAGE",
                        message=f"Page {page_index} contains an out-of-page text block.",
                    )
                )
            if rect.x0 < margin - 3 or rect.x1 > page.rect.width - margin + 3:
                issues.append(
                    ValidationIssue(
                        code="PDF_X_MARGIN_VIOLATION",
                        message=f"Page {page_index} text crosses the selected side margin.",
                    )
                )
            if report_ir.document_title.casefold() in text.casefold():
                title_rects.append((page_index, rect))
        for left_index, (left_rect, _) in enumerate(blocks):
            for right_rect, _ in blocks[left_index + 1 :]:
                if _intersection_ratio(left_rect, right_rect) >= 0.18:
                    issues.append(
                        ValidationIssue(
                            code="PDF_TEXT_BLOCK_OVERLAP",
                            message=f"Page {page_index} contains overlapping text blocks.",
                        )
                    )
                    break
        if style.body_column_mode == "double_column" and _has_column_reversal(
            blocks,
            left_edge=margin,
            right_edge=page.rect.width - margin,
            midpoint=page.rect.width / 2,
        ):
            column_order_ok = False

    if not page_size_ok:
        issues.append(
            ValidationIssue(
                code="PDF_PAGE_SIZE_NOT_A4",
                message="Every report page must use A4 geometry.",
            )
        )
    if blank_pages:
        issues.append(
            ValidationIssue(
                code="PDF_BLANK_PAGE",
                message=f"Unexpected blank pages: {tuple(blank_pages)}.",
            )
        )
    if not column_order_ok:
        issues.append(
            ValidationIssue(
                code="PDF_COLUMN_READING_ORDER",
                message="Two-column text extraction reverses from the right column to the left column.",
            )
        )

    section_titles = {
        report_ir.executive_summary.section_title,
        report_ir.background_goals.section_title,
        "Team Composition",
        report_ir.technical_solution.section_title,
        report_ir.outcomes.section_title,
        report_ir.conclusion.section_title,
    }
    for page_index, title_rect in title_rects:
        for other_page, other_rect, other_text in all_blocks:
            if other_page != page_index or title_rect == other_rect:
                continue
            if any(title.casefold() in other_text.casefold() for title in section_titles) and _intersection_ratio(title_rect, other_rect) >= 0.08:
                issues.append(
                    ValidationIssue(
                        code="PDF_TITLE_GEOMETRY_OVERLAP",
                        message="The document title overlaps section-title geometry.",
                    )
                )
                break

    content_width = A4_WIDTH - (2 * margin)
    wide_tables_ok = all(
        _header_is_wide(document, headers, content_width)
        for headers in _table_headers(report_ir)
    )
    if not wide_tables_ok:
        issues.append(
            ValidationIssue(
                code="PDF_WIDE_TABLE_NOT_FULL_WIDTH",
                message="A wide report table is missing or constrained to one prose column.",
            )
        )

    deduplicated = {
        (issue.code, issue.section_id): issue
        for issue in issues
    }
    return PdfLayoutValidationReport(
        page_count=document.page_count,
        page_size_ok=page_size_ok,
        blank_page_indexes=tuple(blank_pages),
        two_column_reading_order_ok=column_order_ok,
        wide_tables_ok=wide_tables_ok,
        issues=tuple(deduplicated[key] for key in sorted(deduplicated)),
    )


__all__ = [
    "A4_HEIGHT",
    "A4_WIDTH",
    "PdfLayoutValidationReport",
    "validate_page_blocks",
]
