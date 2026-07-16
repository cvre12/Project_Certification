from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from project_report.team.build import TeamComposition


class ReportContentModel(BaseModel):
    """Immutable content-only model shared by the report IR."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class StructuredTable(ReportContentModel):
    """A semantic table with no rendering or visual-style information."""

    headers: tuple[str, ...] = Field(min_length=1)
    rows: tuple[tuple[str, ...], ...] = Field(min_length=1)

    @field_validator("headers")
    @classmethod
    def validate_headers(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if any(not header.strip() for header in value):
            raise ValueError("table headers must not be empty")
        if len(set(value)) != len(value):
            raise ValueError("table headers must be unique")
        return value

    @model_validator(mode="after")
    def validate_row_widths(self) -> "StructuredTable":
        width = len(self.headers)
        if any(len(row) != width for row in self.rows):
            raise ValueError("every table row must have the same number of cells as headers")
        if any(not cell.strip() for row in self.rows for cell in row):
            raise ValueError("table cells must not be empty")
        return self


class BaseSection(ReportContentModel):
    """Common semantic fields present in every generated report section."""

    section_title: str = Field(min_length=1)
    paragraphs: tuple[str, ...] = Field(min_length=1)
    numbered_items: tuple[str, ...] = ()
    used_fact_ids: tuple[str, ...] = ()

    @field_validator("section_title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("section_title must not be blank")
        return value

    @field_validator("paragraphs", "numbered_items")
    @classmethod
    def validate_visible_items(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if any(not item.strip() for item in value):
            raise ValueError("visible section items must not be blank")
        return value

    @field_validator("used_fact_ids")
    @classmethod
    def validate_fact_ids(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(value) != len(set(value)):
            raise ValueError("used_fact_ids must be unique")
        for fact_id in value:
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", fact_id):
                raise ValueError("used_fact_ids must contain stable fact identifiers")
        return value


class ExecutiveSummarySection(BaseSection):
    """Executive summary content generated with the document-title prompt."""

    document_title: str | None = None

    @field_validator("document_title")
    @classmethod
    def validate_proposed_document_title(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("document_title must be null or non-blank")
        return value


class BackgroundGoalsSection(BaseSection):
    """Business background and explicit project goals."""

    goals: tuple[str, ...] = Field(min_length=1)
    table: StructuredTable | None = None

    @field_validator("goals")
    @classmethod
    def validate_goals(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if any(not goal.strip() for goal in value):
            raise ValueError("goals must not be blank")
        return value


class TechnicalSolutionSection(BaseSection):
    """Technical narrative, semantic modules, and an optional strategy table."""

    modules: tuple[str, ...]
    table: StructuredTable | None

    @field_validator("modules")
    @classmethod
    def validate_modules(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if any(not module.strip() for module in value):
            raise ValueError("modules must not be blank")
        return value


class OutcomesSection(BaseSection):
    """Evidence-bounded project outcomes and qualitative impacts."""

    outcomes: tuple[str, ...]
    table: StructuredTable | None

    @field_validator("outcomes")
    @classmethod
    def validate_outcomes(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if any(not outcome.strip() for outcome in value):
            raise ValueError("outcomes must not be blank")
        return value


class ConclusionSection(BaseSection):
    """Fact-bounded conclusion and non-temporal outlook."""


class ReportIR(ReportContentModel):
    """Complete content/structure intermediate representation for one report."""

    document_title: str = Field(min_length=1)
    subtitle: str | None
    executive_summary: ExecutiveSummarySection
    background_goals: BackgroundGoalsSection
    team: TeamComposition
    technical_solution: TechnicalSolutionSection
    outcomes: OutcomesSection
    conclusion: ConclusionSection

    @field_validator("document_title")
    @classmethod
    def validate_document_title(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("document_title must not be blank")
        return value

    @field_validator("subtitle")
    @classmethod
    def validate_subtitle(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("subtitle must be null or non-blank")
        return value


SectionModel = (
    ExecutiveSummarySection
    | BackgroundGoalsSection
    | TechnicalSolutionSection
    | OutcomesSection
    | ConclusionSection
)


__all__ = [
    "BackgroundGoalsSection",
    "BaseSection",
    "ConclusionSection",
    "ExecutiveSummarySection",
    "OutcomesSection",
    "ReportIR",
    "SectionModel",
    "StructuredTable",
    "TechnicalSolutionSection",
]
