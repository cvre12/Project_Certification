from __future__ import annotations

from collections.abc import Mapping, Sequence

from project_report.prompts.models import PromptSpec


class PromptNotFoundError(KeyError):
    """Raised when a requested versioned prompt ID is not registered."""


class PromptVariableError(ValueError):
    """Raised when content prompt variables violate the registry contract."""


_VISUAL_PRESENTATION_KEYS = frozenset(
    {"css", "html", "style_json", "visual_style"}
)


def validate_prompt_variables(
    spec: PromptSpec, variables: Mapping[str, object]
) -> None:
    """Enforce required inputs and keep presentation controls out of content prompts."""

    missing = [name for name in spec.required_inputs if name not in variables]
    if missing:
        raise PromptVariableError(f"missing prompt variables: {missing}")

    forbidden = sorted(_find_visual_presentation_keys(variables))
    if forbidden:
        raise PromptVariableError(
            f"visual presentation variables are not allowed in content prompts: {forbidden}"
        )


def _find_visual_presentation_keys(value: object) -> set[str]:
    found: set[str] = set()
    if isinstance(value, Mapping):
        for key, nested_value in value.items():
            if isinstance(key, str) and key.casefold() in _VISUAL_PRESENTATION_KEYS:
                found.add(key)
            found.update(_find_visual_presentation_keys(nested_value))
    elif isinstance(value, Sequence) and not isinstance(
        value, (str, bytes, bytearray)
    ):
        for item in value:
            found.update(_find_visual_presentation_keys(item))
    return found
