from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Final, Pattern

from project_report.prompts.models import PromptSpec


class PromptNotFoundError(KeyError):
    """Raised when a requested versioned prompt ID is not registered."""


class PromptVariableError(ValueError):
    """Raised when content prompt variables violate the registry contract."""


_VISUAL_PRESENTATION_EXACT_KEYS: Final[Mapping[str, str]] = {
    "body_column_mode": "body_column_mode",
    "color": "color",
    "color_scheme": "color_scheme",
    "colour": "color",
    "colour_scheme": "color_scheme",
    "column": "columns",
    "columns": "columns",
    "css": "css",
    "font": "font",
    "html": "html",
    "layout": "layout",
    "margin": "margin",
    "margins": "margin",
    "page": "page",
    "page_layout": "page_layout",
    "palette": "palette",
    "spacing": "spacing",
    "style_json": "style_json",
    "typography": "typography",
    "visual_style": "visual_style",
}

_VISUAL_ROOT_TOKENS: Final[frozenset[str]] = frozenset(
    {"cover", "list", "section", "table", "title"}
)

_VISUAL_QUALIFIER_TOKENS: Final[frozenset[str]] = frozenset(
    {
        "accent",
        "alignment",
        "appearance",
        "decoration",
        "design",
        "format",
        "frame",
        "guidance",
        "heading",
        "layout",
        "mode",
        "opening",
        "palette",
        "scale",
        "shell",
        "spacing",
        "style",
        "surface",
        "system",
        "treatment",
        "typography",
    }
)

_CONTENT_STRATEGY_KEYS: Final[frozenset[str]] = frozenset(
    {"table_count", "table_mode"}
)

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
                canonical_key = _canonical_presentation_key(key)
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


def _canonical_presentation_key(key: str) -> str | None:
    normalized = _normalize_mapping_key(key)
    if normalized in _CONTENT_STRATEGY_KEYS:
        return None
    exact_match = _VISUAL_PRESENTATION_EXACT_KEYS.get(normalized)
    if exact_match is not None:
        return exact_match

    tokens = tuple(token for token in normalized.split("_") if token)
    token_set = set(tokens)
    if "html" in token_set:
        return "html"
    if "css" in token_set:
        return "css"
    if "style" in token_set and "json" in token_set:
        return "style_json"
    if "visual" in token_set and "style" in token_set:
        return "visual_style"
    if "palette" in token_set:
        return "palette"
    if "font" in token_set:
        return "font"
    if "typography" in token_set:
        return "typography"
    if "color" in token_set or "colour" in token_set:
        return "color_scheme" if "scheme" in token_set else "color"
    if "page" in token_set:
        return "page_layout" if "layout" in token_set else "page"
    if "layout" in token_set:
        return "layout"
    if "column" in token_set or "columns" in token_set:
        return "columns"
    if "margin" in token_set or "margins" in token_set:
        return "margin"
    if "spacing" in token_set:
        return "spacing"
    if token_set.intersection(_VISUAL_ROOT_TOKENS) and token_set.intersection(
        _VISUAL_QUALIFIER_TOKENS
    ):
        return normalized
    return None


def _normalize_mapping_key(key: str) -> str:
    separated_acronyms = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", key)
    separated_words = re.sub(
        r"([a-z0-9])([A-Z])", r"\1_\2", separated_acronyms
    )
    return re.sub(r"[^a-z0-9]+", "_", separated_words.casefold()).strip("_")
