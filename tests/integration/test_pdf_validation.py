from __future__ import annotations

from pathlib import Path
import shutil

import fitz
import pytest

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
from project_report.report.validate import ReportValidationContext
from project_report.report.word_count import count_section_words, count_team_words
from project_report.style.assembler import assemble_style
from project_report.style.registry import load_style_registry
from project_report.style.selector import select_style
from project_report.team.build import TeamComposition, TeamMember
from project_report.typst.builder import build_typst
from project_report.typst.compiler import compile_typst
from project_report.validation.pdf_content import PdfValidationContext, validate_pdf
from project_report.writing_strategy.models import (
    WritingStrategy,
    WritingStrategySelection,
)


ROOT = Path(__file__).resolve().parents[2]
A4 = (210 * 72 / 25.4, 297 * 72 / 25.4)


def _strategy(identifier: str) -> WritingStrategy:
    return WritingStrategy(
        strategy_id=identifier,
        source_node="pdf-validation-test",
        source_index=1,
        prompt_instruction="Use concise structured prose.",
        table_mode="optional_choice",
        table_count=1,
        numbering_mode="optional_choice",
        structure_family="paragraphs_with_optional_table",
    )


def _report() -> ReportIR:
    table = StructuredTable(
        headers=("Control", "Evidence"),
        rows=(
            ("Input boundary", "Frozen values remain unchanged."),
            ("Output boundary", "Visible content remains reviewable."),
        ),
    )
    team = TeamComposition(
        organization="Northbridge Systems",
        role_required=True,
        members=(
            TeamMember(
                full_name="Morgan Reed",
                organization="Northbridge Systems",
                role="Project Lead",
                responsibilities="Coordinates delivery scope and evidence review.",
            ),
            TeamMember(
                full_name="Avery Stone",
                organization="Northbridge Systems",
                role="Technical Analyst",
                responsibilities="Analyzes architecture controls and validation results.",
            ),
            TeamMember(
                full_name="Jordan Blake",
                organization="Northbridge Systems",
                role="Quality Reviewer",
                responsibilities="Reviews document consistency and output quality.",
            ),
        ),
    )
    return ReportIR(
        document_title="Controlled Architecture Review",
        subtitle="Validation-ready technical report",
        executive_summary=ExecutiveSummarySection(
            section_title="Executive Summary",
            document_title="Controlled Architecture Review",
            paragraphs=(
                "The architecture separates frozen content from rendering controls and preserves traceable output boundaries.",
            ),
        ),
        background_goals=BackgroundGoalsSection(
            section_title="Background and Goals",
            paragraphs=(
                "Northbridge Systems requires a deterministic document pipeline with explicit content and layout checks.",
            ),
            goals=(
                "Preserve approved report content.",
                "Expose stable validation evidence.",
            ),
            table=table,
        ),
        team=team,
        technical_solution=TechnicalSolutionSection(
            section_title="Technical Solution",
            paragraphs=(
                "The solution combines text extraction, geometry analysis, and raster sanity checks in one deterministic gate.",
            ),
            numbered_items=(
                "Validate visible text against frozen inputs.",
                "Validate page blocks against selected geometry.",
            ),
            modules=(
                "Content validation compares exact values and ordered structures.",
                "Layout validation inspects blocks, drawings, columns, and tables.",
            ),
            table=table,
        ),
        outcomes=OutcomesSection(
            section_title="Outcomes and Impact",
            paragraphs=(
                "The resulting artifact supports deterministic review through stable issue codes and reproducible evidence.",
            ),
            outcomes=(
                "Frozen values remain visible.",
                "Page geometry remains inspectable.",
            ),
            table=table,
        ),
        conclusion=ConclusionSection(
            section_title="Conclusion",
            paragraphs=(
                "The validation boundary confirms content, layout, and raster integrity without changing frozen report inputs.",
            ),
        ),
    )


def _context(report: ReportIR, *, columns: str = "double_column") -> PdfValidationContext:
    registry = load_style_registry(ROOT / "assets" / "style" / "registry.json")
    style = assemble_style(registry, select_style(registry, seed=0)).model_copy(
        update={"font_family": "Arial", "body_column_mode": columns}
    )
    counts = {
        "executive_summary": count_section_words(report.executive_summary),
        "background_goals": count_section_words(report.background_goals),
        "team": count_team_words(report.team),
        "technical_solution": count_section_words(report.technical_solution),
        "outcomes": count_section_words(report.outcomes),
        "conclusion": count_section_words(report.conclusion),
    }
    budget = WordBudget(total=sum(counts.values()), **counts)
    request = ReportRequest(
        name="Morgan Reed",
        organization="Northbridge Systems",
        position="Project Lead",
        work_content="Coordinates delivery scope and evidence review.",
        team_position=1,
        total_words=budget.total,
        pdf_path=ROOT / "paper.pdf",
    )
    strategies = WritingStrategySelection(
        background_goal=_strategy("background"),
        goal_presentation=_strategy("goals"),
        technical_solution=_strategy("solution"),
        outcomes=_strategy("outcomes"),
    )
    report_context = ReportValidationContext(
        request=request,
        word_budget=budget,
        strategies=strategies,
        allowed_person_names=tuple(member.full_name for member in report.team.members),
        allowed_technical_terms=("Northbridge Systems",),
    )
    return PdfValidationContext(
        report_validation=report_context,
        report_ir=report,
        style=style,
    )


@pytest.fixture(scope="module")
def valid_pdf(tmp_path_factory: pytest.TempPathFactory):
    if shutil.which("typst") is None:
        pytest.skip("typst executable is required for real PDF validation")
    root = tmp_path_factory.mktemp("pdf-validation")
    report = _report()
    context = _context(report)
    source = build_typst(report, context.style, root)
    output = root / "report.pdf"
    attempt = compile_typst(Path(shutil.which("typst") or "typst"), source, output, root)
    assert attempt.succeeded, attempt.stderr
    return output, context


def _synthetic_pdf(
    path: Path,
    pages: tuple[tuple[float, float], ...],
    blocks: tuple[tuple[int, tuple[float, float, float, float], str], ...] = (),
) -> Path:
    document = fitz.open()
    for width, height in pages:
        document.new_page(width=width, height=height)
    for page_index, rect, text in blocks:
        fontname = "china-s" if any("\u3400" <= char <= "\u9fff" for char in text) else "helv"
        document[page_index].insert_textbox(
            fitz.Rect(rect), text, fontsize=11, fontname=fontname
        )
    document.save(path)
    document.close()
    return path


def test_pdf_validator_accepts_real_builder_and_compiler_output(valid_pdf) -> None:
    path, context = valid_pdf

    report = validate_pdf(path, context)

    assert report.is_valid, report.issues
    assert report.page_size_ok is True
    assert report.blank_page_indexes == ()
    assert report.content.title_occurrences == 1
    assert report.content.team_order_ok is True
    assert report.layout.two_column_reading_order_ok is True
    assert report.layout.wide_tables_ok is True
    assert report.images.raster_sanity_ok is True


def test_pdf_validator_supports_plan_split_argument_interface(valid_pdf) -> None:
    path, context = valid_pdf

    report = validate_pdf(
        path,
        context.request,
        context.report_ir,
        context.style,
        context.strategies,
        context.word_budget,
    )

    assert report.is_valid, report.issues


def test_pdf_validator_reports_non_a4_and_blank_pages(tmp_path: Path) -> None:
    context = _context(_report(), columns="single_column")
    path = _synthetic_pdf(tmp_path / "bad-pages.pdf", ((612, 792), A4))

    report = validate_pdf(path, context)

    assert "PDF_PAGE_SIZE_NOT_A4" in report.error_codes
    assert "PDF_BLANK_PAGE" in report.error_codes
    assert report.blank_page_indexes == (0, 1)


def test_pdf_validator_reports_out_of_margin_and_overlapping_text(tmp_path: Path) -> None:
    context = _context(_report(), columns="single_column")
    path = _synthetic_pdf(
        tmp_path / "bad-geometry.pdf",
        (A4,),
        (
            (0, (2, 80, 220, 130), "Controlled Architecture Review"),
            (0, (80, 90, 320, 160), "Executive Summary"),
        ),
    )

    report = validate_pdf(path, context)

    assert "PDF_X_MARGIN_VIOLATION" in report.error_codes
    assert "PDF_TEXT_BLOCK_OVERLAP" in report.error_codes
    assert "PDF_TITLE_GEOMETRY_OVERLAP" in report.error_codes


def test_pdf_validator_reports_frozen_content_team_and_table_defects(tmp_path: Path) -> None:
    context = _context(_report(), columns="single_column")
    text = "\n".join(
        (
            "Controlled Architecture Review",
            "Controlled Architecture Review",
            "Executive Summary",
            "Background and Goals",
            "Technical Solution",
            "Outcomes and Impact",
            "Conclusion",
            "Avery Stone",
            "Morgan Reed",
            "Responsibilities",
            "Northbridge System",
        )
    )
    path = _synthetic_pdf(
        tmp_path / "bad-content.pdf",
        (A4,),
        ((0, (60, 60, 530, 700), text),),
    )

    report = validate_pdf(path, context)

    assert {
        "PDF_TITLE_NOT_UNIQUE",
        "PDF_SECTION_TITLE_MISSING",
        "PDF_FROZEN_CONTENT_MISSING",
        "PDF_TEAM_ORDER_CHANGED",
        "PDF_TEAM_ROLE_COLUMN_MISSING",
        "PDF_TABLE_HEADER_MISSING",
        "PDF_ORGANIZATION_CHANGED",
        "PDF_WORD_COUNT_MISMATCH",
    }.issubset(report.error_codes)


def test_pdf_validator_reports_duplicate_section_titles(tmp_path: Path) -> None:
    context = _context(_report(), columns="single_column")
    text = "\n".join(
        (
            "Controlled Architecture Review",
            "Executive Summary",
            "Executive Summary",
            "Background and Goals",
            "Team Composition",
            "Technical Solution",
            "Outcomes and Impact",
            "Conclusion",
            "Northbridge Systems",
        )
    )
    path = _synthetic_pdf(
        tmp_path / "duplicate-section-title.pdf",
        (A4,),
        ((0, (60, 60, 530, 700), text),),
    )

    report = validate_pdf(path, context)

    assert "PDF_SECTION_TITLE_NOT_UNIQUE" in report.error_codes


def test_pdf_validator_reuses_language_pronoun_date_and_metadata_policy(tmp_path: Path) -> None:
    context = _context(_report(), columns="single_column")
    path = _synthetic_pdf(
        tmp_path / "bad-policy.pdf",
        (A4,),
        (
            (
                0,
                (60, 60, 530, 700),
                "Controlled Architecture Review\n研究结果\nWe updated this report according to the paper in June 2025. Journal of Systems.",
            ),
        ),
    )

    report = validate_pdf(path, context)

    assert {
        "CHINESE_FORBIDDEN",
        "PERSONAL_PRONOUN_FORBIDDEN",
        "DATE_FORBIDDEN",
        "SOURCE_ATTRIBUTION_FORBIDDEN",
        "PUBLICATION_METADATA_FORBIDDEN",
    }.issubset(report.error_codes)


def test_pdf_validator_reports_column_reading_order_defect(tmp_path: Path) -> None:
    context = _context(_report(), columns="double_column")
    margin = 55.0
    path = _synthetic_pdf(
        tmp_path / "bad-columns.pdf",
        (A4,),
        (
            (0, (315, 100, 535, 150), "Right column appears first."),
            (0, (margin, 130, 275, 180), "Left column appears second."),
        ),
    )

    report = validate_pdf(path, context)

    assert "PDF_COLUMN_READING_ORDER" in report.error_codes


def test_pdf_validator_rejects_zero_page_pdf(tmp_path: Path) -> None:
    context = _context(_report())
    path = tmp_path / "zero-pages.pdf"
    path.write_bytes(b"%PDF-1.4\n%%EOF\n")

    report = validate_pdf(path, context)

    assert report.error_codes == ("PDF_ZERO_PAGES",)


def test_pdf_validator_reports_out_of_page_drawing(tmp_path: Path) -> None:
    context = _context(_report(), columns="single_column")
    path = tmp_path / "out-of-page-drawing.pdf"
    document = fitz.open()
    page = document.new_page(width=A4[0], height=A4[1])
    page.insert_text((60, 80), "Controlled Architecture Review")
    page.draw_rect(fitz.Rect(-12, 20, 100, 100), color=(0, 0, 0))
    document.save(path)
    document.close()

    report = validate_pdf(path, context)

    assert "PDF_DRAWING_OUT_OF_PAGE" in report.error_codes


def test_pdf_validator_reports_near_empty_nonblank_raster(tmp_path: Path) -> None:
    context = _context(_report(), columns="single_column")
    path = tmp_path / "near-empty-raster.pdf"
    document = fitz.open()
    page = document.new_page(width=A4[0], height=A4[1])
    page.draw_rect(
        fitz.Rect(60, 60, 61, 61),
        color=(1, 1, 1),
        fill=(1, 1, 1),
    )
    document.save(path)
    document.close()

    report = validate_pdf(path, context)

    assert "PDF_RASTER_NEAR_EMPTY" in report.error_codes
