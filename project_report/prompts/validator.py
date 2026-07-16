from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Final, Pattern

from project_report.prompts.models import PromptSpec


class PromptNotFoundError(KeyError):
    """Raised when a requested versioned prompt ID is not registered."""


class PromptVariableError(ValueError):
    """Raised when content prompt variables violate the registry contract."""


_WRITING_STRATEGY_FIELDS: Final[frozenset[str]] = frozenset(
    {
        "numbering_mode",
        "prompt_instruction",
        "source_index",
        "source_node",
        "strategy_id",
        "structure_family",
        "table_count",
        "table_mode",
    }
)

_HUMANIZER_INPUT_KEYS: Final[frozenset[str]] = frozenset(
    {
        "allowed_fact_ids",
        "allowed_quantitative_claims",
        "primary_organization",
        "pronoun_policy",
        "schema",
        "section",
        "selected_language",
        "word_target",
    }
)

_RESERVED_PRESENTATION_KEYS: Final[Mapping[str, str]] = {
    "body_column_mode": "body_column_mode",
    "css": "css",
    "html": "html",
    "style_json": "style_json",
    "visual_style": "visual_style",
}

_VISUAL_PRESENTATION_TEXT_PATTERNS: Final[tuple[tuple[str, Pattern[str]], ...]] = (
    (
        "css",
        re.compile(
            r"\b(?:background(?:-color)?|border|color|display|font(?:-family|-size|-weight)?|"
            r"line-height|margin|padding|position|text-align)\s*:\s*[^;\n]+",
            re.IGNORECASE,
        ),
    ),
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
        "body_column_mode",
        re.compile(r"\bbody(?:_|-|\s+)column(?:_|-|\s+)mode\b", re.IGNORECASE),
    ),
    (
        "html",
        re.compile(
            r"(?:^|[.!?]\s+)(?:please\s+)?"
            r"(?:emit|export|format|generate|output|render|return|write)\b"
            r"[^.!?\n]{0,96}\bhtml(?:5)?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "css",
        re.compile(
            r"(?:^|[.!?]\s+)(?:please\s+)?"
            r"(?:emit|export|format|generate|output|render|return|write)\b"
            r"[^.!?\n]{0,96}\bcss\b",
            re.IGNORECASE,
        ),
    ),
    (
        "typst",
        re.compile(
            r"(?:^|[.!?]\s+)(?:please\s+)?"
            r"(?:emit|export|format|generate|output|render|return|write)\b"
            r"[^.!?\n]{0,96}\btypst\b",
            re.IGNORECASE,
        ),
    ),
    (
        "visual_style",
        re.compile(
            r"(?:^|[.!?]\s+)(?:please\s+)?"
            r"(?:apply|design|format|lay\s+out|render|set|style|use)\b"
            r"[^.!?\n]{0,96}"
            r"\b(?:columns?|font|margins?|page\s+layouts?|palette|spacing|typography)\b",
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

    if spec.prompt_id == "report.humanizer.section.v1":
        _validate_humanizer_variables(variables)
        return

    _validate_writing_strategy(variables["writing_strategy"])

    forbidden = sorted(_find_legacy_presentation_controls(variables))
    if forbidden:
        raise PromptVariableError(
            f"visual presentation controls are not allowed in content prompts: {forbidden}"
        )


def _validate_humanizer_variables(variables: Mapping[str, object]) -> None:
    actual_keys = frozenset(variables)
    if actual_keys != _HUMANIZER_INPUT_KEYS:
        raise PromptVariableError(
            "humanizer prompt variables must use the exact frozen input keys: "
            f"{sorted(_HUMANIZER_INPUT_KEYS)}"
        )
    if variables["selected_language"] != "English":
        raise PromptVariableError("humanizer selected_language must be 'English'")
    primary_organization = variables["primary_organization"]
    if not isinstance(primary_organization, str) or not primary_organization.strip():
        raise PromptVariableError("humanizer primary_organization must be non-empty")
    word_target = variables["word_target"]
    if isinstance(word_target, bool) or not isinstance(word_target, int) or word_target < 0:
        raise PromptVariableError(
            "humanizer word_target must be a non-negative integer"
        )
    if not isinstance(variables["section"], Mapping):
        raise PromptVariableError("humanizer section must be a JSON object")
    if not isinstance(variables["schema"], Mapping):
        raise PromptVariableError("humanizer schema must be a JSON object")
    for field_name in ("allowed_fact_ids", "allowed_quantitative_claims"):
        value = variables[field_name]
        if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
            raise PromptVariableError(f"humanizer {field_name} must be an array")
        if any(not isinstance(item, str) for item in value):
            raise PromptVariableError(
                f"humanizer {field_name} must contain only strings"
            )
    pronoun_policy = variables["pronoun_policy"]
    if not isinstance(pronoun_policy, str) or not pronoun_policy.strip():
        raise PromptVariableError("humanizer pronoun_policy must be non-empty")


def _validate_writing_strategy(value: object) -> None:
    if isinstance(value, str):
        return
    if not isinstance(value, Mapping):
        raise PromptVariableError("writing_strategy must be a string or mapping")

    unsupported: set[str] = set()
    for key, nested_value in value.items():
        canonical_key = _canonical_field_name(key)
        if not isinstance(key, str) or key not in _WRITING_STRATEGY_FIELDS:
            unsupported.add(canonical_key)
            unsupported.update(
                _find_nested_mapping_fields(nested_value, canonical_key)
            )
        else:
            unsupported.update(_find_nested_mapping_fields(nested_value, key))

    if unsupported:
        raise PromptVariableError(
            f"unsupported writing_strategy fields: {sorted(unsupported)}"
        )


def _find_nested_mapping_fields(value: object, path: str) -> set[str]:
    found: set[str] = set()
    if isinstance(value, Mapping):
        for key, nested_value in value.items():
            canonical_key = _canonical_field_name(key)
            nested_path = f"{path}.{canonical_key}"
            found.add(nested_path)
            found.update(_find_nested_mapping_fields(nested_value, nested_path))
    elif isinstance(value, Sequence) and not isinstance(
        value, (str, bytes, bytearray)
    ):
        for index, item in enumerate(value):
            found.update(_find_nested_mapping_fields(item, f"{path}[{index}]"))
    return found


def _canonical_field_name(key: object) -> str:
    normalized = _normalize_mapping_key(str(key))
    return normalized or repr(key)


def _find_legacy_presentation_controls(value: object) -> set[str]:
    found: set[str] = set()
    if isinstance(value, Mapping):
        for key, nested_value in value.items():
            if isinstance(key, str):
                canonical_key = _RESERVED_PRESENTATION_KEYS.get(
                    _normalize_mapping_key(key)
                )
                if canonical_key is not None:
                    found.add(canonical_key)
            found.update(_find_legacy_presentation_controls(nested_value))
    elif isinstance(value, Sequence) and not isinstance(
        value, (str, bytes, bytearray)
    ):
        for item in value:
            found.update(_find_legacy_presentation_controls(item))
    elif isinstance(value, str):
        for canonical_name, pattern in _VISUAL_PRESENTATION_TEXT_PATTERNS:
            if pattern.search(value):
                found.add(canonical_name)
    return found


def _normalize_mapping_key(key: str) -> str:
    separated_acronyms = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", key)
    separated_words = re.sub(
        r"([a-z0-9])([A-Z])", r"\1_\2", separated_acronyms
    )
    return re.sub(r"[^a-z0-9]+", "_", separated_words.casefold()).strip("_")
