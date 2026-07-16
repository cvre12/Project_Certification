"""Versioned content-prompt registry and composition helpers."""

from project_report.prompts.composer import compose_prompt, compose_prompt_spec
from project_report.prompts.models import ComposedPrompt, PromptSpec
from project_report.prompts.registry import PROMPT_REGISTRY, get_prompt_spec
from project_report.prompts.validator import (
    PromptNotFoundError,
    PromptVariableError,
)

__all__ = [
    "ComposedPrompt",
    "PROMPT_REGISTRY",
    "PromptNotFoundError",
    "PromptSpec",
    "PromptVariableError",
    "compose_prompt",
    "compose_prompt_spec",
    "get_prompt_spec",
]
