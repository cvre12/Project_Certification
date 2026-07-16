from __future__ import annotations

from functools import lru_cache
import re
import subprocess
from typing import Final

from project_report.style.models import StyleSpec
from project_report.typst.escape import _typst_string


_MARGIN_PATTERN: Final = re.compile(r"^(?:12|13|14|15|16|17|18)mm$")
_COLOR_PATTERN: Final = re.compile(r"^#[0-9A-Fa-f]{6}$")
_COLOR_FIELDS: Final = (
    "primary",
    "secondary",
    "accent",
    "neutral_bg",
    "title_fg",
)


class MissingTypstFontError(RuntimeError):
    """Raised before Typst can silently substitute a frozen font family."""


@lru_cache(maxsize=1)
def _installed_typst_fonts() -> frozenset[str]:
    try:
        result = subprocess.run(
            ["typst", "fonts"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except FileNotFoundError as error:
        raise RuntimeError(
            "Typst is not installed or is not on PATH; install Typst 0.14.2 "
            "before serializing a report style."
        ) from error
    if result.returncode != 0:
        details = result.stderr.strip() or "no diagnostic was returned"
        raise RuntimeError(f"Unable to inspect Typst fonts: {details}")
    return frozenset(
        line.strip() for line in result.stdout.splitlines() if line.strip()
    )


def _require_frozen_font(font_family: str) -> None:
    if font_family in _installed_typst_fonts():
        return
    raise MissingTypstFontError(
        f'The frozen Typst font "{font_family}" is not installed. '
        "Typst font fallback is disabled, so the document was not generated. "
        "On Windows, install the exact font family (right-click the font file "
        "and choose 'Install for all users'), then run `typst fonts` to verify "
        "that the family name appears."
    )


def _style_key(name: str) -> str:
    return name.replace("_", "-")


def _serialize_data_value(value: object) -> str:
    if isinstance(value, str):
        return _typst_string(value)
    if isinstance(value, tuple):
        items = ", ".join(_serialize_data_value(item) for item in value)
        if len(value) == 1:
            items += ","
        return f"({items})"
    raise TypeError(f"Unsupported StyleSpec value type: {type(value).__name__}")


def serialize_style(style: StyleSpec) -> str:
    """Serialize one frozen StyleSpec into a closed Typst data dictionary.

    Only the validated page margin and validated colors become Typst values.
    Every other StyleSpec field is encoded as string data. No field can create
    imports, file paths, content blocks, or arbitrary Typst expressions.
    """

    if not isinstance(style, StyleSpec):
        raise TypeError("serialize_style requires a StyleSpec")
    if not _MARGIN_PATTERN.fullmatch(style.page_side_margin):
        raise ValueError(
            "page_side_margin must be one of 12mm through 18mm"
        )
    _require_frozen_font(style.font_family)

    payload = style.model_dump(mode="python")
    lines = [
        "// Generated data only. Do not interpolate user Typst code.",
        "#let project-style = (",
    ]
    for name, value in payload.items():
        key = _style_key(name)
        if name == "page_side_margin":
            serialized = value
        elif name in _COLOR_FIELDS:
            if not isinstance(value, str) or not _COLOR_PATTERN.fullmatch(value):
                raise ValueError(f"{name} must be a six-digit hexadecimal color")
            serialized = f"rgb({_typst_string(value.upper())})"
        else:
            serialized = _serialize_data_value(value)
        lines.append(f"  {key}: {serialized},")
    lines.append(")")
    lines.append("")
    return "\n".join(lines)
