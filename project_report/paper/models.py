from enum import Enum
from pathlib import Path
import re
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    field_validator,
    model_validator,
)


class PaperModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ExtractedPage(PaperModel):
    page_number: PositiveInt
    text: str


class ExtractedPaper(PaperModel):
    source_path: Path
    source_sha256: str | None = None
    pages: tuple[ExtractedPage, ...]

    @field_validator("source_sha256")
    @classmethod
    def validate_source_sha256(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("source_sha256 must be a lowercase SHA-256 digest")
        return value

    @model_validator(mode="after")
    def validate_page_numbers(self) -> "ExtractedPaper":
        numbers = [page.page_number for page in self.pages]
        if numbers != sorted(set(numbers)):
            raise ValueError("extracted page numbers must be unique and increasing")
        return self


class CleanedPage(PaperModel):
    page_number: PositiveInt
    text: str


class CleanedPaper(PaperModel):
    source_path: Path
    source_sha256: str | None = None
    pages: tuple[CleanedPage, ...]

    @field_validator("source_sha256")
    @classmethod
    def validate_source_sha256(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("source_sha256 must be a lowercase SHA-256 digest")
        return value

    @model_validator(mode="after")
    def validate_page_numbers(self) -> "CleanedPaper":
        numbers = [page.page_number for page in self.pages]
        if numbers != sorted(set(numbers)):
            raise ValueError("cleaned page numbers must be unique and increasing")
        return self


class PaperChunk(PaperModel):
    chunk_id: str
    chunk_index: int = Field(ge=0)
    source_sha256: str
    source_pages: tuple[PositiveInt, ...] = Field(min_length=1)
    text: str = Field(min_length=1)


class AllowedFactCategory(str, Enum):
    technical_domain = "technical_domain"
    industry_context = "industry_context"
    industry_pain_points = "industry_pain_points"
    technical_objectives = "technical_objectives"
    methods = "methods"
    system_components = "system_components"
    validation_methods = "validation_methods"
    measurable_findings = "measurable_findings"
    application_scenarios = "application_scenarios"
    business_value_candidates = "business_value_candidates"
    constraints = "constraints"


PROHIBITED_FACT_CATEGORIES = frozenset(
    {
        "paper_title",
        "authors",
        "affiliations",
        "doi",
        "journal",
        "conference",
        "publication_details",
        "dates",
        "references",
        "citations",
        "patents",
        "ip_identifiers",
        "formulas",
        "equations",
        "figures",
        "tables",
        "captions",
    }
)


class TechnicalFact(PaperModel):
    fact_id: str
    category: AllowedFactCategory
    statement: str
    source_pages: tuple[PositiveInt, ...] = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    allowed_for_report: Literal[True]

    @field_validator("fact_id", "statement", mode="before")
    @classmethod
    def validate_nonempty_text(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("value must be a string")
        stripped = value.strip()
        if not stripped:
            raise ValueError("value must not be empty")
        return stripped

    @field_validator("fact_id")
    @classmethod
    def validate_fact_id(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", value):
            raise ValueError("fact_id must be a stable identifier")
        return value

    @field_validator("category", mode="before")
    @classmethod
    def reject_prohibited_categories(cls, value: object) -> object:
        if isinstance(value, str) and value.strip().lower() in PROHIBITED_FACT_CATEGORIES:
            raise ValueError("prohibited paper metadata cannot be allowed for report use")
        return value

    @field_validator("source_pages", mode="before")
    @classmethod
    def require_integer_source_pages(cls, value: object) -> object:
        if not isinstance(value, (list, tuple)) or any(
            isinstance(page, bool) or not isinstance(page, int) for page in value
        ):
            raise ValueError("source_pages must be an array of integers")
        return value

    @field_validator("source_pages")
    @classmethod
    def validate_source_pages(cls, value: tuple[int, ...]) -> tuple[int, ...]:
        if len(value) != len(set(value)):
            raise ValueError("source_pages must not contain duplicates")
        return value

    @field_validator("confidence", mode="before")
    @classmethod
    def require_numeric_confidence(cls, value: object) -> object:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("confidence must be a JSON number")
        return value

    @field_validator("allowed_for_report", mode="before")
    @classmethod
    def require_explicit_report_permission(cls, value: object) -> object:
        if value is not True:
            raise ValueError("allowed_for_report must be the JSON boolean true")
        return value


class ProhibitedPaperMetadata(PaperModel):
    paper_title: str | None
    authors: tuple[str, ...]
    affiliations: tuple[str, ...]
    organizations: tuple[str, ...]
    doi: str | None
    publication_details: tuple[str, ...]
    dates: tuple[str, ...]
    references_citations: tuple[str, ...]
    patents_ip_identifiers: tuple[str, ...]
    formulas_equations: tuple[str, ...]
    figure_table_content_captions: tuple[str, ...]


class TechnicalFacts(PaperModel):
    facts: tuple[TechnicalFact, ...]
    technical_terms: tuple[str, ...]
    prohibited: ProhibitedPaperMetadata

    @model_validator(mode="after")
    def validate_unique_fact_ids(self) -> "TechnicalFacts":
        fact_ids = [fact.fact_id for fact in self.facts]
        if len(fact_ids) != len(set(fact_ids)):
            raise ValueError("fact_id values must be unique")
        return self


class PaperChunkResult(PaperModel):
    chunk_id: str
    chunk_index: int = Field(ge=0)
    technical_facts: tuple[TechnicalFact, ...]
    technical_terms: tuple[str, ...]
    organizations: tuple[str, ...]
    prohibited: ProhibitedPaperMetadata


class PaperIngestionReport(PaperModel):
    source_sha256: str
    chunk_count: int = Field(ge=1)
    candidate_count: int = Field(ge=1)
    accepted_fact_count: int = Field(ge=0)
    duplicate_fact_count: int = Field(ge=0)


class ComposedPrompt(PaperModel):
    system: str
    user: str
    response_schema: dict[str, Any]
