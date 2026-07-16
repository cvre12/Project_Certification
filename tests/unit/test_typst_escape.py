from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from project_report.typst.escape import typst_text


@pytest.mark.parametrize(
    "value",
    (
        "#let hacked = true",
        "[brackets] {braces}",
        'A "quoted" value',
        r"C:\paper\source.pdf",
        '#import "payload.typ": *\n#let path = "../../secret"',
        "*bold* _emphasis_ $x^2$ @citation <label>",
    ),
)
def test_user_text_is_serialized_as_inert_content(value: str) -> None:
    encoded = typst_text(value)

    assert encoded.startswith("[")
    assert encoded.endswith("]")
    assert value not in encoded
    assert encoded.count("#") == 1
    assert encoded.startswith("[#text(")


def test_serialized_user_text_compiles_to_exact_visible_text(tmp_path: Path) -> None:
    value = '#import "payload.typ": * [x] {y} C:\\paper\\source.pdf'
    source = tmp_path / "escaped.typ"
    output = tmp_path / "escaped.pdf"
    source.write_text(
        f"#let escaped = {typst_text(value)}\n#escaped",
        encoding="utf-8",
    )

    import subprocess

    result = subprocess.run(
        ["typst", "compile", str(source), str(output)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert result.returncode == 0, result.stderr
    with fitz.open(output) as document:
        rendered = "".join(page.get_text() for page in document).strip()
    assert rendered == value
