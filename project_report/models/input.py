from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, PositiveInt, computed_field, model_validator


class ReportRequest(BaseModel):
    """Validated user input captured without adding workflow choices."""

    model_config = ConfigDict(frozen=True)

    name: str
    organization: str
    position: str
    work_content: str
    team_position: PositiveInt
    total_words: PositiveInt
    pdf_path: Path
    output_language: Literal["English"] = "English"

    @computed_field
    @property
    def pdf_filename(self) -> str:
        return self.pdf_path.name


class WordBudget(BaseModel):
    """An exact allocation of the requested final English word total."""

    model_config = ConfigDict(frozen=True)

    total: PositiveInt
    executive_summary: int
    background_goals: int
    team: int
    technical_solution: int
    outcomes: int
    conclusion: int

    @model_validator(mode="after")
    def validate_exact_total(self) -> "WordBudget":
        if any(count < 0 for count in self.section_counts.values()):
            raise ValueError("section word counts must not be negative")
        if sum(self.section_counts.values()) != self.total:
            raise ValueError("section word counts must sum to total")
        return self

    @property
    def section_counts(self) -> dict[str, int]:
        return {
            "executive_summary": self.executive_summary,
            "background_goals": self.background_goals,
            "team": self.team,
            "technical_solution": self.technical_solution,
            "outcomes": self.outcomes,
            "conclusion": self.conclusion,
        }
