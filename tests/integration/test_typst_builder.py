from __future__ import annotations

from pathlib import Path
import subprocess

import fitz
import pytest

from project_report.errors import UnknownSkeletonError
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
SKELETONS = tuple(REGISTRY.skeleton_profiles)
FROZEN_SENTENCES = (
    "A bounded summary preserves every approved statement exactly.",
    "The operating context remains tied to approved evidence.",
    "The first goal establishes a traceable delivery boundary.",
    "The second goal keeps implementation decisions reviewable.",
    "The solution separates validated inputs from deterministic rendering.",
    "A closed component registry prevents silent visual fallback.",
    "The outcome is a reproducible report source with stable content.",
    "The conclusion retains the frozen evidence boundary without expansion.",
)
ADDITIONAL_VISIBLE_SENTENCES = (
    "Validate evidence and rendering boundaries.",
    "Maintain deterministic report assembly.",
    "Validate frozen inputs.",
    "Render approved components.",
    "Stable source output.",
    "Reviewable visual structure.",
)


def _report(*, role_required: bool = True) -> ReportIR:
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
            role="Research Lead" if role_required else None,
            responsibilities="Validate evidence and rendering boundaries.",
        ),
        TeamMember(
            full_name="Elian Voss",
            organization="Northbridge Systems",
            role="Technical Analyst" if role_required else None,
            responsibilities="Maintain deterministic report assembly.",
        ),
    )
    return ReportIR(
        document_title="Deterministic Project Report",
        subtitle="A frozen evidence and rendering dossier",
        executive_summary=ExecutiveSummarySection(
            document_title="Deterministic Project Report",
            section_title="Executive Summary",
            paragraphs=(FROZEN_SENTENCES[0],),
        ),
        background_goals=BackgroundGoalsSection(
            section_title="Background and Goals",
            paragraphs=(FROZEN_SENTENCES[1],),
            goals=(FROZEN_SENTENCES[2], FROZEN_SENTENCES[3]),
            table=table,
        ),
        team=TeamComposition(
            organization="Northbridge Systems",
            role_required=role_required,
            members=members,
        ),
        technical_solution=TechnicalSolutionSection(
            section_title="Technical Solution",
            paragraphs=(FROZEN_SENTENCES[4],),
            numbered_items=("Validate frozen inputs.", "Render approved components."),
            modules=(FROZEN_SENTENCES[5],),
            table=table,
        ),
        outcomes=OutcomesSection(
            section_title="Outcomes and Impact",
            paragraphs=(FROZEN_SENTENCES[6],),
            outcomes=("Stable source output.", "Reviewable visual structure."),
            table=table,
        ),
        conclusion=ConclusionSection(
            section_title="Conclusion",
            paragraphs=(FROZEN_SENTENCES[7],),
        ),
    )


def _style(skeleton: str, *, columns: str = "double_column"):
    for seed in range(10000):
        selection = select_style(REGISTRY, seed=seed)
        if selection.skeleton == skeleton:
            return assemble_style(REGISTRY, selection).model_copy(
                update={"font_family": "Arial", "body_column_mode": columns}
            )
    raise AssertionError(f"no deterministic seed selected {skeleton}")


@pytest.mark.parametrize("skeleton", SKELETONS)
def test_builder_creates_task_local_source_that_really_compiles(
    tmp_path: Path, skeleton: str
) -> None:
    run_dir = tmp_path / skeleton
    report = _report()
    source_path = build_typst(report, _style(skeleton), run_dir)

    assert source_path == run_dir / "typst" / "report.typ"
    assert source_path.is_file()
    assert (run_dir / "typst" / "style.typ").is_file()
    assert (run_dir / "typst" / "document.typ").is_file()
    selected = run_dir / "typst" / "skeletons" / f"{skeleton}.typ"
    assert selected.is_file()
    assert not any(
        path.stem in set(SKELETONS) - {skeleton}
        for path in (run_dir / "typst" / "skeletons").glob("*.typ")
    )

    source = source_path.read_text(encoding="utf-8")
    document_source = (run_dir / "typst" / "document.typ").read_text(encoding="utf-8")
    assert f'#import "skeletons/{skeleton}.typ": render-report' in source
    assert "../" not in source
    assert "body-flow.with" not in source
    for sentence in FROZEN_SENTENCES + ADDITIONAL_VISIBLE_SENTENCES:
        assert sentence in document_source

    output = run_dir / "report.pdf"
    result = subprocess.run(
        ["typst", "compile", "--root", str(run_dir), str(source_path), str(output)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    with fitz.open(output) as document:
        visible = "\n".join(page.get_text() for page in document)
    normalized_visible = " ".join(visible.split())
    for sentence in FROZEN_SENTENCES + ADDITIONAL_VISIBLE_SENTENCES:
        assert sentence in normalized_visible
    assert report.subtitle in normalized_visible
    assert "Name" in visible
    assert "Role" in visible
    assert "Responsibilities" in visible


def test_builder_preserves_role_optional_team_table_contract(tmp_path: Path) -> None:
    source = build_typst(
        _report(role_required=False),
        _style("academic_journal", columns="single_column"),
        tmp_path,
    )
    output = tmp_path / "report.pdf"
    subprocess.run(
        ["typst", "compile", "--root", str(tmp_path), str(source), str(output)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    with fitz.open(output) as document:
        visible = "\n".join(page.get_text() for page in document)
    assert "Name" in visible
    assert "Responsibilities" in visible
    assert "Role" not in visible


def test_builder_rejects_unknown_skeleton_without_creating_a_run(
    tmp_path: Path,
) -> None:
    style = _style("academic_journal").model_copy(
        update={"skeleton": "../../user-controlled.typ"}
    )

    with pytest.raises(UnknownSkeletonError, match="No skeleton is registered"):
        build_typst(_report(), style, tmp_path)

    assert not (tmp_path / "typst").exists()


def test_builder_refuses_to_overwrite_an_existing_typst_run(tmp_path: Path) -> None:
    build_typst(_report(), _style("academic_journal"), tmp_path)

    with pytest.raises(FileExistsError, match="already exists"):
        build_typst(_report(), _style("academic_journal"), tmp_path)


def test_builder_source_tree_is_byte_reproducible(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    build_typst(_report(), _style("technical_whitepaper"), first)
    build_typst(_report(), _style("technical_whitepaper"), second)

    def source_bytes(root: Path) -> dict[str, bytes]:
        return {
            path.relative_to(root).as_posix(): path.read_bytes()
            for path in sorted(root.rglob("*"))
            if path.is_file()
        }

    assert source_bytes(first / "typst") == source_bytes(second / "typst")


def test_report_text_cannot_create_an_import_or_path(tmp_path: Path) -> None:
    payload = '#import "evil.typ": * [PAYLOAD]'
    report = _report().model_copy(update={"document_title": payload})
    source = build_typst(report, _style("strategy_memo"), tmp_path)
    output = tmp_path / "report.pdf"

    result = subprocess.run(
        ["typst", "compile", "--root", str(tmp_path), str(source), str(output)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert not (tmp_path / "evil.typ").exists()
    assert '#import "evil.typ"' not in source.read_text(encoding="utf-8")
    with fitz.open(output) as document:
        visible = " ".join(
            "\n".join(page.get_text() for page in document).split()
        )
    assert payload in visible
