from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Final

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from project_report.prompts.models import ComposedPrompt, PromptSpec
from project_report.prompts.registry import get_prompt_spec
from project_report.prompts.validator import validate_prompt_variables


_PROMPT_ROOT: Final[Path] = Path(__file__).resolve().parents[2] / "assets" / "prompts"
_TASK_INSERTION_INDEX: Final[int] = 4


def compose_prompt(
    prompt_id: str, variables: dict[str, object]
) -> ComposedPrompt:
    """Compose one registered content prompt with deterministic policy ordering."""

    spec = get_prompt_spec(prompt_id)
    env = _build_environment()
    return _compose_prompt(spec, variables, env)


def _compose_prompt(
    spec: PromptSpec,
    variables: Mapping[str, object],
    env: Environment,
) -> ComposedPrompt:
    validate_prompt_variables(spec, variables)
    response_schema = _load_response_schema(spec)
    render_variables = dict(variables)
    render_variables["response_schema_json"] = json.dumps(
        response_schema, ensure_ascii=False, indent=2
    )

    template_files = list(spec.common_policy_files)
    template_files.insert(_TASK_INSERTION_INDEX, spec.task_file)
    blocks = [
        env.get_template(path).render(**render_variables).strip()
        for path in template_files
    ]
    return ComposedPrompt(
        system="\n\n".join(blocks),
        user=json.dumps(variables, ensure_ascii=False),
        response_schema=response_schema,
    )


def _build_environment() -> Environment:
    return Environment(
        loader=FileSystemLoader(_PROMPT_ROOT),
        undefined=StrictUndefined,
        autoescape=False,
        keep_trailing_newline=False,
    )


def _load_response_schema(spec: PromptSpec) -> dict[str, Any]:
    schema_path = _PROMPT_ROOT / spec.output_schema_file
    payload = json.loads(schema_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise TypeError(f"prompt response schema must be a JSON object: {schema_path}")
    return payload
