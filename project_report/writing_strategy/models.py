from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


ChoiceMode = Literal["required", "forbidden", "optional_choice"]


class WritingStrategy(BaseModel):
    """One migrated structural instruction for a report section."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    strategy_id: str = Field(min_length=1)
    source_node: str = Field(min_length=1)
    source_index: int = Field(ge=1)
    prompt_instruction: str = Field(min_length=1)
    table_mode: ChoiceMode
    table_count: int = Field(ge=0)
    numbering_mode: ChoiceMode
    structure_family: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_structure_controls(self) -> "WritingStrategy":
        if self.table_mode == "forbidden" and self.table_count != 0:
            raise ValueError("table_count must be zero when tables are forbidden")
        if self.table_mode == "required" and self.table_count < 1:
            raise ValueError("table_count must be positive when tables are required")
        if self.table_mode == "optional_choice" and self.table_count != 1:
            raise ValueError("optional table choices must declare one possible table")
        if (self.table_mode == "optional_choice") != (
            self.numbering_mode == "optional_choice"
        ):
            raise ValueError(
                "table and numbering optional_choice modes must be paired"
            )
        return self


class WritingStrategySelection(BaseModel):
    """The four structural strategies selected for one report."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    background_goal: WritingStrategy
    goal_presentation: WritingStrategy
    technical_solution: WritingStrategy
    outcomes: WritingStrategy
