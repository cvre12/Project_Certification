from pydantic import BaseModel, ConfigDict

from project_report.paper.models import ComposedPrompt


class PromptSpec(BaseModel):
    """Immutable file-backed definition for one versioned content prompt."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    prompt_id: str
    source_nodes: tuple[str, ...]
    required_inputs: tuple[str, ...]
    common_policy_files: tuple[str, ...]
    task_file: str
    output_schema_file: str


__all__ = ["ComposedPrompt", "PromptSpec"]
