from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator


class BusinessContext(BaseModel):
    """Frozen organization context used by team and report planning tasks."""

    model_config = ConfigDict(frozen=True)

    organization: str
    organization_kind: Literal["academic", "corporate"]
    domain: str
    role_required: bool

    @model_validator(mode="after")
    def validate_role_mode(self) -> "BusinessContext":
        if self.organization_kind == "academic" and self.role_required:
            raise ValueError("academic organizations must not require roles")
        if self.organization_kind == "corporate" and not self.role_required:
            raise ValueError("corporate organizations must require roles")
        return self
