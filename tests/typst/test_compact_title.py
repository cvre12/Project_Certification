from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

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


def _style(style_registry, **updates):
    base = assemble_style(style_registry, select_style(style_registry, seed=0))
    return base.model_copy(
        update={
            "font_family": "Arial",
            "body_column_mode": "single_column",
            "title_decoration_mode": "none",
            "title_system": "centered_masthead",
            "cover_layout": "journal_cover",
            "cover_frame_mode": "none",
            "title_scale_mode": "standard",
            "title_alignment_mode": "centered",
            "title_surface_mode": "plain",
            "title_container_mode": "none",
            "title_accent_mode": "none",
            "title_case_mode": "title_case",
            "subtitle_mode": "short_descriptor",
            "section_opening": "thin_rules",
            **updates,
        }
    )


def _compile(tmp_path: Path, style, body: str):
    shutil.copytree(TYPST_ASSETS, tmp_path / "typst")
    probe = tmp_path / "probe"
    probe.mkdir()
    (probe / "style.typ").write_text(serialize_style(style), encoding="utf-8")
    main = probe / "main.typ"
    main.write_text(
        "\n".join(
            (
                '#import "../typst/base/page.typ": configure-page',
                '#import "../typst/base/typography.typ": configure-typography',
                '#import "../typst/base/colors.typ": configure-colors',
                '#import "style.typ": project-style',
                '#import "../typst/covers/layouts.typ": render-cover',
                '#show: configure-page(project-style)',
                '#show: configure-typography(project-style)',
                '#show: configure-colors(project-style)',
                body,
            )
        ),
        encoding="utf-8",
    )
    output = probe / "main.pdf"
    result = subprocess.run(
        ["typst", "compile", "--root", str(tmp_path), str(main), str(output)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return result, output


def _first_page_text(path: Path) -> str:
    with fitz.open(path) as document:
        return document[0].get_text()


def _single_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


@pytest.mark.parametrize(
    ("title", "alignment", "surface"),
    (
        ("Compact Feasibility Assessment", "centered", "plain"),
        (
            "Reliability Architecture for Modular Signal Processing and Adaptive Review Control",
            "left",
            "soft_tint",
        ),
        ("Operational Evidence Review", "split", "high_contrast_block"),
        ("Bounded Interface Validation", "narrow_column", "framed_panel"),
    ),
)
def test_compact_cover_keeps_title_and_executive_summary_on_first_page(
    tmp_path: Path, style_registry, title: str, alignment: str, surface: str
) -> None:
    style = _style(
        style_registry,
        cover_layout="journal_cover",
        title_alignment_mode=alignment,
        title_surface_mode=surface,
    )
    result, output = _compile(
        tmp_path,
        style,
        "\n".join(
            (
                f'#render-cover("{title}", "Original Organization", "Rank One", project-style)',
                '#heading(level: 1, "Executive Summary")',
                "Validation evidence remains compact enough to start on the opening page.",
            )
        ),
    )

    assert result.returncode == 0, result.stderr
    first_page = _first_page_text(output)
    normalized = _single_line(first_page)
    assert normalized.count(title) == 1
    assert "Original Organization" in first_page
    assert re.search(rf"{re.escape(title)}\s+Rank One", normalized)
    assert "Executive Summary" in first_page
    assert "Project Report" not in first_page
    assert "PROJECT REPORT" not in first_page
    assert "PROJECT PUBLICATION" not in first_page


def test_compact_cover_handles_long_title_without_midword_breaks(
    tmp_path: Path, style_registry
) -> None:
    title = (
        "Reliable Interoperability Assessment for Configurable Measurement "
        "Pipelines with Structured Validation"
    )
    style = _style(
        style_registry,
        cover_layout="journal_cover",
        title_alignment_mode="left",
        title_scale_mode="assertive",
    )
    result, output = _compile(
        tmp_path,
        style,
        "\n".join(
            (
                f'#render-cover("{title}", "Original Organization", "Rank One", project-style)',
                '#heading(level: 1, "Executive Summary")',
                "The opening summary starts after the bounded title region.",
            )
        ),
    )

    assert result.returncode == 0, result.stderr
    first_page = _first_page_text(output)
    assert "Interoperability" in first_page
    assert "Inter-\noperability" not in first_page
    assert "Measurement" in first_page
    assert "Measure-\nment" not in first_page
    assert "Executive Summary" in first_page


def test_non_compact_cover_layout_remains_full_cover_component(
    tmp_path: Path, style_registry
) -> None:
    style = _style(style_registry, cover_layout="centered_cover")
    result, output = _compile(
        tmp_path,
        style,
        "\n".join(
            (
                '#render-cover("Full Cover Treatment", "Original Organization", "Rank One", project-style)',
                '#heading(level: 1, "Executive Summary")',
                "The summary follows the cover treatment.",
            )
        ),
    )

    assert result.returncode == 0, result.stderr
    first_page = _first_page_text(output)
    assert "Full Cover Treatment" in first_page
    assert "Executive Summary" in first_page


def test_title_and_cover_dispatch_counts_remain_closed(style_registry) -> None:
    title_source = (TYPST_ASSETS / "titles" / "title-systems.typ").read_text(
        encoding="utf-8"
    )
    cover_source = (TYPST_ASSETS / "covers" / "layouts.typ").read_text(
        encoding="utf-8"
    )

    for token in style_registry.title_systems:
        assert title_source.count(f'style.title-system == "{token}"') == 1
    for token in style_registry.cover_layouts:
        assert cover_source.count(f'style.cover-layout == "{token}"') == 1
    assert len(style_registry.title_systems) == 29
    assert len(style_registry.cover_layouts) == 12
