from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator, model_validator

from project_report.models.input import ReportRequest
from project_report.paper.models import ComposedPrompt


_PROMPT_PATH = (
    Path(__file__).resolve().parents[2]
    / "assets"
    / "prompts"
    / "tasks"
    / "business-context.xml"
)

_BUSINESS_CONTEXT_KEYS = frozenset(
    {
        "organization",
        "organization_kind",
        "domain",
        "job_position",
        "business_context",
        "role_required",
    }
)


class BusinessContextError(ValueError):
    """Raised when the business-context model response violates the task contract."""


class BusinessContextClient(Protocol):
    """Minimal adapter interface for a model call owned by workflow wiring."""

    def generate(self, prompt: ComposedPrompt) -> str: ...


class BusinessContext(BaseModel):
    """Frozen organization context used by team and report planning tasks."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    organization: str
    organization_kind: Literal["academic", "corporate"]
    domain: str
    job_position: str = ""
    business_context: str = ""
    role_required: bool

    @field_validator("organization", "domain", mode="before")
    @classmethod
    def validate_required_text(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("value must be a string")
        if not value.strip():
            raise ValueError("value must not be empty")
        return value

    @field_validator("job_position", "business_context", mode="before")
    @classmethod
    def validate_optional_compat_text(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("value must be a string")
        return value

    @model_validator(mode="after")
    def validate_role_mode(self) -> "BusinessContext":
        if self.organization_kind == "academic" and self.role_required:
            raise ValueError("academic organizations must not require roles")
        if self.organization_kind == "corporate" and not self.role_required:
            raise ValueError("corporate organizations must require roles")
        if "role_required" in self.business_context.casefold():
            raise ValueError("role_required must not enter business_context prose")
        return self


def build_business_context_prompt(request: ReportRequest) -> ComposedPrompt:
    """Compose the XML business-context extraction prompt for one request."""

    system = _PROMPT_PATH.read_text(encoding="utf-8")
    user_payload = {
        "organization": request.organization,
        "job_position": request.position,
        "work_content": request.work_content,
    }
    return ComposedPrompt(
        system=system,
        user=json.dumps(user_payload, ensure_ascii=False, indent=2),
        response_schema={
            "type": "object",
            "additionalProperties": False,
            "required": sorted(_BUSINESS_CONTEXT_KEYS),
            "properties": {
                "organization": {"type": "string"},
                "organization_kind": {"enum": ["academic", "corporate"]},
                "domain": {"type": "string"},
                "job_position": {"type": "string"},
                "business_context": {"type": "string"},
                "role_required": {"type": "boolean"},
            },
        },
    )


def build_business_context(
    request: ReportRequest,
    client: BusinessContextClient,
) -> BusinessContext:
    """Call the supplied model adapter and validate the strict JSON response."""

    prompt = build_business_context_prompt(request)
    response = client.generate(prompt)
    if not isinstance(response, str):
        raise BusinessContextError("business context response must be a string")
    return parse_business_context_response(response, request)


def parse_business_context_response(
    response: str,
    request: ReportRequest,
) -> BusinessContext:
    """Parse and validate the exact Task D JSON output contract."""

    try:
        payload = json.loads(response)
    except json.JSONDecodeError as error:
        raise BusinessContextError("business context response must be strict JSON") from error

    if not isinstance(payload, dict):
        raise BusinessContextError("business context response must be a strict JSON object")

    keys = frozenset(str(key) for key in payload)
    if keys != _BUSINESS_CONTEXT_KEYS:
        raise BusinessContextError(
            "business context response must use the strict JSON keys: "
            f"{sorted(_BUSINESS_CONTEXT_KEYS)}"
        )

    _require_exact(payload, "organization", request.organization)
    _require_exact(payload, "job_position", request.position)

    organization_kind = payload.get("organization_kind")
    if (
        request.organization == "Massachusetts Institute of Technology"
        and organization_kind != "academic"
    ):
        raise BusinessContextError(
            "Massachusetts Institute of Technology must be classified as academic"
        )

    try:
        context = BusinessContext.model_validate(payload)
    except ValidationError as error:
        raise BusinessContextError(str(error)) from error

    if not context.job_position:
        raise BusinessContextError("job_position must not be empty")
    if not context.business_context.strip():
        raise BusinessContextError("business_context must not be empty")

    return context


def _require_exact(payload: dict[str, Any], key: str, expected: str) -> None:
    actual = payload.get(key)
    if actual != expected:
        raise BusinessContextError(
            f"{key} must match input verbatim; expected {expected!r}, got {actual!r}"
        )


__all__ = [
    "BusinessContext",
    "BusinessContextClient",
    "BusinessContextError",
    "build_business_context",
    "build_business_context_prompt",
    "parse_business_context_response",
]
