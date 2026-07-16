from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Final, Pattern

from project_report.prompts.models import PromptSpec


class PromptNotFoundError(KeyError):
    """Raised when a requested versioned prompt ID is not registered."""


class PromptVariableError(ValueError):
    """Raised when content prompt variables violate the registry contract."""


_VISUAL_PRESENTATION_KEY_ALIASES: Final[Mapping[str, str]] = {
    "css": "css",
    "html": "html",
    "style json": "style_json",
    "style-json": "style_json",
    "style_json": "style_json",
    "visual style": "visual_style",
    "visual-style": "visual_style",
    "visual_style": "visual_style",
}

_VISUAL_PRESENTATION_TEXT_PATTERNS: Final[tuple[tuple[str, Pattern[str]], ...]] = (
    ("css", re.compile(r"\bcss\b", re.IGNORECASE)),
    (
        "css",
        re.compile(
            r"\b(?:background(?:-color)?|border|color|display|font(?:-family|-size|-weight)?|"
            r"line-height|margin|padding|position|text-align)\s*:\s*[^;\n]+",
            re.IGNORECASE,
        ),
    ),
    ("html", re.compile(r"\bhtml(?:5)?\b", re.IGNORECASE)),
    (
        "html",
        re.compile(r"</?[a-z][a-z0-9:-]*(?:\s[^<>]*)?>", re.IGNORECASE),
    ),
    (
        "style_json",
        re.compile(r"\bstyle(?:_|-|\s+)json\b", re.IGNORECASE),
    ),
    (
        "visual_style",
        re.compile(r"\bvisual(?:_|-|\s+)style\b", re.IGNORECASE),
    ),
    (
        "visual_style",
        re.compile(
            r"\b(?:apply|design|format|lay\s+out|render|set|style|use)\b.{0,48}"
            r"\b(?:accent\s+colou?r|colou?r\s+scheme|columns?|document\s+layout|font|"
            r"margins?|page\s+layout|palette|presentation\s+style|spacing|typography)\b",
            re.IGNORECASE,
        ),
    ),
)


def validate_prompt_variables(
    spec: PromptSpec, variables: Mapping[str, object]
) -> None:
    """Enforce required inputs and keep presentation controls out of content prompts."""

    missing = [name for name in spec.required_inputs if name not in variables]
    if missing:
        raise PromptVariableError(f"missing prompt variables: {missing}")

    forbidden = sorted(_find_visual_presentation_controls(variables))
    if forbidden:
        raise PromptVariableError(
            f"visual presentation controls are not allowed in content prompts: {forbidden}"
        )


def _find_visual_presentation_controls(value: object) -> set[str]:
    found: set[str] = set()
    if isinstance(value, Mapping):
        for key, nested_value in value.items():
            if isinstance(key, str):
                canonical_key = _VISUAL_PRESENTATION_KEY_ALIASES.get(key.casefold())
                if canonical_key is not None:
                    found.add(canonical_key)
            found.update(_find_visual_presentation_controls(nested_value))
    elif isinstance(value, Sequence) and not isinstance(
        value, (str, bytes, bytearray)
    ):
        for item in value:
            found.update(_find_visual_presentation_controls(item))
    elif isinstance(value, str):
        for canonical_name, pattern in _VISUAL_PRESENTATION_TEXT_PATTERNS:
            if pattern.search(value):
                found.add(canonical_name)
    return found
