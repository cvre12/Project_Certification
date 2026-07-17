from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess

import fitz
import pytest

from project_report.style.assembler import assemble_style
from project_report.style.registry import load_style_registry
from project_report.style.selector import select_style
from project_report.typst.serialize import serialize_style


ROOT = Path(__file__).resolve().parents[2]
TYPST_ASSETS = ROOT / "assets" / "typst"


@pytest.fixture(scope="module")
def style_registry():
    return load_style_registry(ROOT / "assets" / "style" / "registry.json")


def _base_style(style_registry):
    return assemble_style(
        style_registry,
        select_style(style_registry, seed=0),
    ).model_copy(
        update={
            "font_family": "Arial",
            "body_column_mode": "single_column",
            "section_opening": "thin_rules",
            "section_shell": "soft_panels",
            "divider_system": "hairline",
            "table_style": "academic_minimal",
            "spacing_rhythm": "balanced",
            "typography_mode": "sans_clean",
        }
    )


@dataclass(frozen=True)
class CompileResult:
    returncode: int
    stderr: str
    output: Path


class TeamProbeRunner:
    def __init__(self, tmp_path: Path) -> None:
        self.root = tmp_path
        shutil.copytree(TYPST_ASSETS, self.root / "typst")

    def compile_team(self, name: str, style, team: str) -> CompileResult:
        probe = self.root / name
        probe.mkdir()
        (probe / "style.typ").write_text(serialize_style(style), encoding="utf-8")
        main = probe / "main.typ"
        main.write_text(
            "\n".join(
                (
                    '#import "../typst/base/page.typ": configure-page',
                    '#import "../typst/base/typography.typ": configure-typography',
                    '#import "../typst/base/colors.typ": configure-colors',
                    '#import "../typst/content/team-section.typ": render-team-section',
                    '#import "style.typ": project-style',
                    '#show: configure-page(project-style)',
                    '#show: configure-typography(project-style)',
                    '#show: configure-colors(project-style)',
                    f'#render-team-section("03", {team}, project-style)',
                )
            ),
            encoding="utf-8",
        )
        output = probe / "main.pdf"
        result = subprocess.run(
            [
                "typst",
                "compile",
                "--root",
                str(self.root),
                str(main),
                str(output),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        return CompileResult(result.returncode, result.stderr, output)


@pytest.fixture
def team_probe_runner(tmp_path: Path) -> TeamProbeRunner:
    return TeamProbeRunner(tmp_path)


def _pdf_text(path: Path) -> str:
    with fitz.open(path) as document:
        return "\n".join(page.get_text() for page in document)


def _team(role_required: bool, members: tuple[tuple[str, str | None, str], ...]) -> str:
    rendered_members = []
    for full_name, role, responsibilities in members:
        role_value = "none" if role is None else f'"{role}"'
        rendered_members.append(
            "("
            f'full-name: "{full_name}", '
            f"role: {role_value}, "
            f'responsibilities: "{responsibilities}"'
            ")"
        )
    return (
        "("
        f"role-required: {str(role_required).lower()}, "
        f"members: ({', '.join(rendered_members)},)"
        ")"
    )


def test_team_section_keeps_academic_table_to_name_and_responsibilities(
    style_registry, team_probe_runner: TeamProbeRunner
) -> None:
    style = _base_style(style_registry)
    team = _team(
        False,
        (
            ("Avery Chen", "Principal Investigator", "Coordinates technical validation."),
            ("Morgan Lee", "Research Associate", "Maintains evaluation evidence."),
        ),
    )

    result = team_probe_runner.compile_team("academic-team", style, team)

    assert result.returncode == 0, result.stderr
    text = _pdf_text(result.output)
    assert "Team Composition" in text
    assert "Name" in text
    assert "Responsibilities" in text
    assert "Role" not in text
    assert "role_required" not in text
    assert "role-required" not in text
    assert "Position" not in text
    assert "Job Title" not in text


def test_team_section_uses_role_column_only_for_complete_corporate_roles(
    style_registry, team_probe_runner: TeamProbeRunner
) -> None:
    style = _base_style(style_registry)
    complete_team = _team(
        True,
        (
            ("Riley Stone", "Program Lead", "Coordinates delivery readiness."),
            ("Jordan Vale", "Systems Engineer", "Maintains integration evidence."),
        ),
    )
    incomplete_team = _team(
        True,
        (
            ("Riley Stone", "Program Lead", "Coordinates delivery readiness."),
            ("Jordan Vale", "", "Maintains integration evidence."),
        ),
    )

    complete = team_probe_runner.compile_team("corporate-complete", style, complete_team)
    incomplete = team_probe_runner.compile_team(
        "corporate-incomplete", style, incomplete_team
    )

    assert complete.returncode == 0, complete.stderr
    assert incomplete.returncode == 0, incomplete.stderr
    assert "Role" in _pdf_text(complete.output)
    assert "Role" not in _pdf_text(incomplete.output)


def test_team_section_allows_long_responsibilities_to_continue_with_headers(
    style_registry, team_probe_runner: TeamProbeRunner
) -> None:
    style = _base_style(style_registry).model_copy(
        update={"table_style": "consulting_grid", "section_shell": "pure_flow"}
    )
    long_responsibility = " ".join(
        ["Maintains bounded technical evidence across validation streams."] * 42
    )
    members = tuple(
        (f"Member {index}", f"Specialist {index}", long_responsibility)
        for index in range(1, 7)
    )
    team = _team(True, members)

    result = team_probe_runner.compile_team("long-team", style, team)

    assert result.returncode == 0, result.stderr
    with fitz.open(result.output) as document:
        assert document.page_count >= 2
        page_texts = [page.get_text() for page in document]
    visible_text = "\n".join(page_texts)
    for index in range(1, 7):
        assert f"Member {index}" in visible_text
    assert any("Responsibilities" in page_text for page_text in page_texts[1:])


@pytest.mark.parametrize("organization_kind", ("academic", "corporate"))
@pytest.mark.parametrize("body_column_mode", ("single_column", "double_column"))
@pytest.mark.parametrize(
    "table_style", ("academic_minimal", "consulting_grid", "engineering_sheet")
)
def test_team_section_style_combinations_compile_real_pdfs(
    style_registry,
    team_probe_runner: TeamProbeRunner,
    organization_kind: str,
    body_column_mode: str,
    table_style: str,
) -> None:
    style = _base_style(style_registry).model_copy(
        update={
            "body_column_mode": body_column_mode,
            "table_style": table_style,
            "section_shell": "framed_sections",
            "spacing_rhythm": "airy",
            "typography_mode": "docs_ui",
        }
    )
    role_required = organization_kind == "corporate"
    role = "Delivery Lead" if role_required else "Research Lead"
    team = _team(
        role_required,
        (
            ("Taylor Quinn", role, "Coordinates bounded delivery evidence."),
            ("Casey Lin", "Reviewer", "Checks source-aligned implementation evidence."),
        ),
    )

    result = team_probe_runner.compile_team(
        f"{organization_kind}-{body_column_mode}-{table_style}",
        style,
        team,
    )

    assert result.returncode == 0, result.stderr
    text = _pdf_text(result.output)
    assert "Taylor Quinn" in text
    assert "Casey Lin" in text


def test_team_presentation_source_is_full_width_and_style_driven() -> None:
    team_table = (TYPST_ASSETS / "content" / "team-table.typ").read_text(
        encoding="utf-8"
    )
    team_section_path = TYPST_ASSETS / "content" / "team-section.typ"
    assert team_section_path.exists()
    team_section = team_section_path.read_text(encoding="utf-8")

    assert "width: 100%" in team_table
    assert "body-flow" not in team_section
    assert "columns(" not in team_section
