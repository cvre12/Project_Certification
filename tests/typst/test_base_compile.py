from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import fitz
import pytest

from project_report.style.assembler import assemble_style
from project_report.style.registry import load_style_registry
from project_report.style.selector import select_style
from project_report.typst.serialize import MissingTypstFontError, serialize_style


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "assets" / "typst" / "base"
APPROVED_FONTS = (
    "Times New Roman",
    "Arial",
    "Calibri",
    "Computer Modern",
    "New Computer Modern",
    "Georgia",
)
PDF_FONT_MARKERS = {
    "Times New Roman": ("TimesNewRoman",),
    "Arial": ("Arial",),
    "Calibri": ("Calibri",),
    "Computer Modern": ("ComputerModern", "CMR"),
    "New Computer Modern": ("NewCM",),
    "Georgia": ("Georgia",),
}


def _base_style():
    registry = load_style_registry(ROOT / "assets" / "style" / "registry.json")
    return assemble_style(registry, select_style(registry, 0))


def _installed_fonts() -> set[str]:
    result = subprocess.run(
        ["typst", "fonts"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def _compile(tmp_path: Path, style, body: str = "BASE-FLOW-PROBE"):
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
    return result, output_path, style_path.read_text(encoding="utf-8")


@pytest.mark.parametrize("font_family", APPROVED_FONTS)
def test_every_frozen_font_compiles_or_reports_actionable_missing_font(
    tmp_path: Path, font_family: str
) -> None:
    style = _base_style().model_copy(update={"font_family": font_family})

    if font_family not in _installed_fonts():
        with pytest.raises(MissingTypstFontError) as captured:
            serialize_style(style)
        diagnostic = str(captured.value)
        assert font_family in diagnostic
        assert "Windows" in diagnostic
        assert "install" in diagnostic.lower()
        return

    result, output, serialized = _compile(tmp_path, style)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert f'font-family: "{font_family}"' in serialized
    assert output.is_file()
    with fitz.open(output) as document:
        embedded_names = " ".join(font[3] for font in document[0].get_fonts())
    assert any(
        marker in embedded_names for marker in PDF_FONT_MARKERS[font_family]
    )


@pytest.mark.parametrize("margin_mm", (12, 13, 14, 15, 16, 17, 18))
def test_page_is_a4_with_exact_style_x_margin(
    tmp_path: Path, margin_mm: int
) -> None:
    style = _base_style().model_copy(
        update={
            "page_side_margin": f"{margin_mm}mm",
            "font_family": "Arial",
            "body_column_mode": "single_column",
        }
    )
    marker_width_mm = 210 - (2 * margin_mm)
    body = (
        f'#rect(width: 100%, height: 2mm, fill: rgb("#000000")) '
        f'#metadata({marker_width_mm}) <expected-width>'
    )

    result, output, _ = _compile(tmp_path, style, body)
    assert result.returncode == 0, result.stderr
    with fitz.open(output) as document:
        page = document[0]
        assert page.rect.width == pytest.approx(210 * 72 / 25.4, abs=0.1)
        assert page.rect.height == pytest.approx(297 * 72 / 25.4, abs=0.1)
        drawings = page.get_drawings()
    black_rects = [
        drawing["rect"]
        for drawing in drawings
        if drawing.get("fill") == (0.0, 0.0, 0.0)
    ]
    assert black_rects
    assert black_rects[0].x0 == pytest.approx(margin_mm * 72 / 25.4, abs=0.2)
    assert black_rects[0].y0 == pytest.approx(14 * 72 / 25.4, abs=0.2)
    assert black_rects[0].width == pytest.approx(
        marker_width_mm * 72 / 25.4,
        abs=0.2,
    )


@pytest.mark.parametrize("column_mode", ("single_column", "double_column"))
def test_base_flow_supports_frozen_column_mode(
    tmp_path: Path, column_mode: str
) -> None:
    style = _base_style().model_copy(
        update={"body_column_mode": column_mode, "font_family": "Arial"}
    )
    result, output, _ = _compile(
        tmp_path,
        style,
        '#rect(width: 100%, height: 2mm, fill: rgb("#000000"))',
    )

    assert result.returncode == 0, result.stderr
    with fitz.open(output) as document:
        drawings = document[0].get_drawings()
    black_rects = [
        drawing["rect"]
        for drawing in drawings
        if drawing.get("fill") == (0.0, 0.0, 0.0)
    ]
    assert black_rects
    content_width_mm = 210 - (2 * int(style.page_side_margin[:-2]))
    if column_mode == "double_column":
        expected_width_mm = (content_width_mm - 8) / 2
    else:
        expected_width_mm = content_width_mm
    assert black_rects[0].width == pytest.approx(
        expected_width_mm * 72 / 25.4,
        abs=0.2,
    )


def test_serializer_rejects_style_code_injection() -> None:
    style = _base_style().model_copy(
        update={
            "page_side_margin": '12mm)\n#import "evil.typ": *\n#let x = (',
            "font_family": "Arial",
        }
    )

    with pytest.raises(ValueError, match="page_side_margin"):
        serialize_style(style)


def test_serialized_style_text_cannot_import_or_execute_payload(
    tmp_path: Path,
) -> None:
    payload = '#import "evil.typ": * #let hacked = true [PAYLOAD]'
    style = _base_style().model_copy(
        update={"title_guidance": payload, "font_family": "Arial"}
    )

    result, output, _ = _compile(
        tmp_path,
        style,
        "#text(project-style.title-guidance)",
    )

    assert result.returncode == 0, result.stderr
    assert not (tmp_path / "evil.typ").exists()
    with fitz.open(output) as document:
        rendered = "".join(page.get_text() for page in document).strip()
    assert rendered.startswith(payload)


def test_base_typography_reads_frozen_font_without_selection_or_fallback() -> None:
    source = (BASE / "typography.typ").read_text(encoding="utf-8")

    assert "font: style.font-family" in source
    assert "fallback: false" in source
    assert "random" not in source
    assert "font-family:" not in source
