from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

from project_report.paper.models import ComposedPrompt
from project_report.prompts.composer import compose_prompt_spec
from project_report.prompts.models import PromptSpec
from project_report.report.models import (
    BackgroundGoalsSection,
    BaseSection,
    ConclusionSection,
    ExecutiveSummarySection,
    OutcomesSection,
    TechnicalSolutionSection,
)


class ModelClient(Protocol):
    """Minimal structured-generation client used by section generation."""

    def generate(self, prompt: ComposedPrompt) -> object: ...


SectionType = TypeVar("SectionType", bound=BaseSection)


_SECTION_CONTRACTS: Mapping[str, tuple[str, type[BaseSection]]] = {
    "executive_summary": ("report.title_summary.v1", ExecutiveSummarySection),
    "background_goals": ("report.background_goals.v1", BackgroundGoalsSection),
    "technical_solution": ("report.technical_solution.v1", TechnicalSolutionSection),
    "outcomes": ("report.outcomes_impact.v1", OutcomesSection),
    "conclusion": ("report.conclusion.v1", ConclusionSection),
}


def generate_section(
    section_id: str,
    context: Mapping[str, object] | BaseModel,
    prompt_registry: Mapping[str, PromptSpec],
    model_client: ModelClient | Callable[[ComposedPrompt], object],
) -> BaseSection:
    """Generate one complete typed section through an injected prompt registry."""

    try:
        prompt_id, section_model = _SECTION_CONTRACTS[section_id]
    except KeyError as exc:
        raise ValueError(f"unknown report section: {section_id}") from exc
    try:
        spec = prompt_registry[prompt_id]
    except KeyError as exc:
        raise KeyError(
            f"prompt registry has no contract for section {section_id!r}: {prompt_id}"
        ) from exc

    variables = _prepare_section_variables(section_id, _json_ready_mapping(context))
    prompt = compose_prompt_spec(spec, variables)
    response = invoke_model_client(model_client, prompt)
    payload = parse_model_object(response)
    validate_schema_object_shape(payload, prompt.response_schema)
    return section_model.model_validate(payload)


def invoke_model_client(
    model_client: ModelClient | Callable[[ComposedPrompt], object],
    prompt: ComposedPrompt,
) -> object:
    """Invoke the small supported family of structured model-client adapters."""

    generate = getattr(model_client, "generate", None)
    if callable(generate):
        return generate(prompt)
    complete = getattr(model_client, "complete", None)
    if callable(complete):
        return complete(prompt)
    if callable(model_client):
        return model_client(prompt)
    raise TypeError("model_client must provide generate(prompt), complete(prompt), or be callable")


def parse_model_object(response: object) -> Mapping[str, Any]:
    """Normalize a structured response without relaxing section schema validation."""

    if isinstance(response, Mapping):
        return response
    if isinstance(response, BaseModel):
        return response.model_dump(mode="json")
    if isinstance(response, (bytes, bytearray)):
        response = response.decode("utf-8")
    if isinstance(response, str):
        payload = json.loads(response)
        if not isinstance(payload, dict):
            raise TypeError("model response must decode to one JSON object")
        return payload
    for attribute in ("output_text", "content"):
        nested = getattr(response, attribute, None)
        if isinstance(nested, str):
            return parse_model_object(nested)
    raise TypeError("model response must be a mapping or JSON object string")


def validate_schema_object_shape(
    payload: Mapping[str, Any],
    schema: Mapping[str, Any],
) -> None:
    """Enforce top-level JSON-schema closure before applying typed validation."""

    required = schema.get("required", ())
    if not isinstance(required, list):
        raise TypeError("response schema required must be an array")
    missing = sorted(set(required) - set(payload))
    if missing:
        raise ValueError(f"model response is missing required schema fields: {missing}")
    if schema.get("additionalProperties") is False:
        properties = schema.get("properties", {})
        if not isinstance(properties, Mapping):
            raise TypeError("response schema properties must be an object")
        extras = sorted(set(payload) - set(properties))
        if extras:
            raise ValueError(f"model response has undeclared schema fields: {extras}")


def _json_ready_mapping(context: Mapping[str, object] | BaseModel) -> dict[str, object]:
    if isinstance(context, BaseModel):
        raw = context.model_dump(mode="json")
    elif isinstance(context, Mapping):
        raw = dict(context)
    else:
        raise TypeError("section generation context must be a mapping or Pydantic model")
    return {key: _json_ready(value) for key, value in raw.items()}


def _prepare_section_variables(
    section_id: str,
    variables: dict[str, object],
) -> dict[str, object]:
    prepared = dict(variables)
    selection = prepared.pop("strategies", prepared.pop("writing_strategies", None))
    if selection is not None:
        if not isinstance(selection, Mapping):
            raise TypeError("strategies must be a WritingStrategySelection mapping")
        selection_key = {
            "background_goals": "background_goal",
            "technical_solution": "technical_solution",
            "outcomes": "outcomes",
        }.get(section_id)
        if selection_key is not None:
            prepared["writing_strategy"] = _validated_strategy_mapping(
                selection.get(selection_key), selection_key
            )
        if section_id == "background_goals":
            prepared["goal_presentation_strategy"] = _validated_strategy_mapping(
                selection.get("goal_presentation"), "goal_presentation"
            )
    if section_id == "background_goals" and "goal_presentation_strategy" not in prepared:
        raise ValueError(
            "background_goals generation requires both background_goal and "
            "goal_presentation frozen strategies"
        )
    if section_id == "background_goals":
        prepared["writing_strategy"] = _validated_strategy_mapping(
            prepared.get("writing_strategy"), "background_goal"
        )
        prepared["goal_presentation_strategy"] = _validated_strategy_mapping(
            prepared.get("goal_presentation_strategy"), "goal_presentation"
        )
    return prepared


def _validated_strategy_mapping(value: object, field_name: str) -> dict[str, object]:
    from project_report.writing_strategy.models import WritingStrategy

    if value is None:
        raise ValueError(f"missing frozen writing strategy: {field_name}")
    return WritingStrategy.model_validate(value).model_dump(mode="json")


def _json_ready(value: object) -> object:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, Mapping):
        return {str(key): _json_ready(nested) for key, nested in value.items()}
    if isinstance(value, (tuple, list, set, frozenset)):
        return [_json_ready(item) for item in value]
    return value


__all__ = [
    "ModelClient",
    "generate_section",
    "invoke_model_client",
    "parse_model_object",
    "validate_schema_object_shape",
]
