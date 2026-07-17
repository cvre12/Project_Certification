from __future__ import annotations

from pathlib import Path
import subprocess

import fitz
import pytest

from project_report.report.models import (
    BackgroundGoalsSection,
    ConclusionSection,
    ExecutiveSummarySection,
    OutcomesSection,
    ReportIR,
    StructuredTable,
    TechnicalSolutionSection,
)
from project_report.style.assembler import assemble_style
from project_report.style.registry import load_style_registry
from project_report.style.selector import select_style
from project_report.team.build import TeamComposition, TeamMember
from project_report.typst.builder import build_typst


ROOT = Path(__file__).resolve().parents[2]
REGISTRY = load_style_registry(ROOT / "assets" / "style" / "registry.json")


def _report() -> ReportIR:
    table = StructuredTable(
        headers=("Area", "Decision", "Evidence"),
        rows=(
            ("Input", "Validate", "Frozen facts"),
            ("Output", "Render", "Report source"),
        ),
    )
    members = (
        TeamMember(
            full_name="Iris Vale",
            organization="Northbridge Systems",
            role="Research Lead",
            responsibilities="Validate evidence and rendering boundaries.",
        ),
        TeamMember(
            full_name="Elian Voss",
            organization="Northbridge Systems",
            role="Technical Analyst",
            responsibilities="Maintain deterministic report assembly.",
        ),
    )
    return ReportIR(
        document_title="Deterministic Project Report",
        subtitle="A frozen evidence and rendering dossier",
        executive_summary=ExecutiveSummarySection(
            document_title="Deterministic Project Report",
            section_title="Executive Summary",
            paragraphs=("A bounded summary preserves every approved statement exactly.",),
        ),
        background_goals=BackgroundGoalsSection(
            section_title="Background and Goals",
            paragraphs=("The operating context remains tied to approved evidence.",),
            goals=("The first goal establishes a traceable delivery boundary.",),
            table=table,
        ),
        team=TeamComposition(
            organization="Northbridge Systems",
            role_required=True,
            members=members,
        ),
        technical_solution=TechnicalSolutionSection(
            section_title="Technical Solution",
            paragraphs=("The solution separates validated inputs from deterministic rendering.",),
            numbered_items=("Validate frozen inputs.",),
            modules=("A closed component registry prevents silent visual fallback.",),
            table=table,
        ),
        outcomes=OutcomesSection(
            section_title="Outcomes and Impact",
            paragraphs=("The outcome is a reproducible report source with stable content.",),
            outcomes=("Stable source output.",),
            table=table,
        ),
        conclusion=ConclusionSection(
            section_title="Conclusion",
            paragraphs=("The conclusion retains the frozen evidence boundary without expansion.",),
        ),
    )


def _style(*, cover_layout: str, page_number_mode: str):
    for seed in range(10000):
        selection = select_style(REGISTRY, seed=seed)
        if selection.skeleton == "academic_journal":
            return assemble_style(REGISTRY, selection).model_copy(
                update={
                    "font_family": "Arial",
                    "cover_layout": cover_layout,
                    "page_number_mode": page_number_mode,
                    "disclaimer_mode": "first_page",
                    "body_column_mode": "single_column",
                }
            )
    raise AssertionError("no deterministic seed selected academic_journal")


def _compile(run_dir: Path, style) -> Path:
    source = build_typst(_report(), style, run_dir)
    output = run_dir / "report.pdf"
    result = subprocess.run(
        ["typst", "compile", "--root", str(run_dir), str(source), str(output)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return output


def _digits(page: fitz.Page) -> list[str]:
    return [word[4] for word in page.get_text("words") if word[4].isdigit()]


def _single_line(text: str) -> str:
    return " ".join(text.split())


def test_disclaimer_page_stays_on_page_one_and_cover_starts_page_two(
    tmp_path: Path,
) -> None:
    output = _compile(
        tmp_path / "compact",
        _style(cover_layout="journal_cover", page_number_mode="bottom_center"),
    )

    with fitz.open(output) as document:
        assert document.page_count >= 2
        assert "Disclaimer" in document[0].get_text()
        assert "Deterministic Project Report" not in document[0].get_text()
        assert "Deterministic Project Report" in _single_line(document[1].get_text())
        assert _digits(document[0]) == []
        assert "1" in _digits(document[1])


@pytest.mark.parametrize("page_number_mode", ("bottom_center", "bottom_right"))
def test_disclaimer_plus_full_cover_hides_page_one_and_page_two_numbers(
    tmp_path: Path, page_number_mode: str
) -> None:
    output = _compile(
        tmp_path / page_number_mode,
        _style(cover_layout="centered_cover", page_number_mode=page_number_mode),
    )

    with fitz.open(output) as document:
        assert document.page_count >= 3
        assert "Disclaimer" in document[0].get_text()
        assert "Deterministic Project Report" in _single_line(document[1].get_text())
        assert _digits(document[0]) == []
        assert _digits(document[1]) == []
        assert "1" in _digits(document[2])
