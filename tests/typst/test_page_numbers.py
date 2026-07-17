from __future__ import annotations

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
BASE = ROOT / "assets" / "typst" / "base"
PT_PER_MM = 72 / 25.4


def _base_style():
    registry = load_style_registry(ROOT / "assets" / "style" / "registry.json")
    return assemble_style(registry, select_style(registry, 0)).model_copy(
        update={
            "font_family": "Arial",
            "page_side_margin": "14mm",
            "cover_layout": "journal_cover",
            "disclaimer_mode": "none",
        }
    )


def _compile(tmp_path: Path, style, body: str):
    base_path = tmp_path / "base"
    shutil.copytree(BASE, base_path)
    style_path = tmp_path / "style.typ"
    main_path = tmp_path / "main.typ"
    output_path = tmp_path / "main.pdf"
    style_path.write_text(serialize_style(style), encoding="utf-8")
    main_path.write_text(
        "\n".join(
            (
                '#import "base/page.typ": configure-page',
                '#import "base/typography.typ": configure-typography',
                '#import "base/colors.typ": configure-colors',
                '#import "base/flow.typ": body-flow',
                '#import "style.typ": project-style',
                "#show: configure-page(project-style)",
                "#show: configure-typography(project-style)",
                "#show: configure-colors(project-style)",
                "#show: body-flow.with(project-style)",
                body,
            )
        ),
        encoding="utf-8",
    )
    result = subprocess.run(
        ["typst", "compile", str(main_path), str(output_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return result, output_path


def _page_number_words(page: fitz.Page) -> list[tuple[float, float, float, float, str]]:
    return [
        (word[0], word[1], word[2], word[3], word[4])
        for word in page.get_text("words")
        if word[4].isdigit()
    ]


def test_none_mode_compiles_without_visible_page_numbers(tmp_path: Path) -> None:
    style = _base_style().model_copy(update={"page_number_mode": "none"})

    result, output = _compile(tmp_path, style, "ALPHA")

    assert result.returncode == 0, result.stderr
    with fitz.open(output) as document:
        assert document.page_count == 1
        assert _page_number_words(document[0]) == []


def test_bottom_center_page_number_is_centered_in_bottom_safe_area(
    tmp_path: Path,
) -> None:
    style = _base_style().model_copy(update={"page_number_mode": "bottom_center"})

    result, output = _compile(tmp_path, style, "ALPHA")

    assert result.returncode == 0, result.stderr
    with fitz.open(output) as document:
        page = document[0]
        words = _page_number_words(page)
        assert [word[4] for word in words] == ["1"]
        x0, _y0, x1, y1, _text = words[0]
        assert (x0 + x1) / 2 == pytest.approx(page.rect.width / 2, abs=2.0)
        assert y1 > page.rect.height - (14 * PT_PER_MM)


def test_bottom_right_page_number_aligns_to_page_safe_margin(
    tmp_path: Path,
) -> None:
    style = _base_style().model_copy(update={"page_number_mode": "bottom_right"})

    result, output = _compile(tmp_path, style, "ALPHA")

    assert result.returncode == 0, result.stderr
    with fitz.open(output) as document:
        page = document[0]
        words = _page_number_words(page)
        assert [word[4] for word in words] == ["1"]
        _x0, _y0, x1, y1, _text = words[0]
        assert x1 == pytest.approx(
            page.rect.width - (14 * PT_PER_MM),
            abs=2.0,
        )
        assert y1 > page.rect.height - (14 * PT_PER_MM)


def test_double_column_body_keeps_page_number_in_page_footer(
    tmp_path: Path,
) -> None:
    style = _base_style().model_copy(
        update={
            "body_column_mode": "double_column",
            "page_number_mode": "bottom_right",
        }
    )

    result, output = _compile(
        tmp_path,
        style,
        '#rect(width: 100%, height: 2mm, fill: rgb("#000000"))',
    )

    assert result.returncode == 0, result.stderr
    with fitz.open(output) as document:
        page = document[0]
        words = _page_number_words(page)
        assert [word[4] for word in words] == ["1"]
        assert words[0][2] == pytest.approx(
            page.rect.width - (14 * PT_PER_MM),
            abs=2.0,
        )
