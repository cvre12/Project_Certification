"""Page-aware paper extraction, cleaning, and technical-fact contracts."""

from project_report.paper.clean import clean_extracted_paper, clean_pages
from project_report.paper.extract import extract_pdf
from project_report.paper.facts import build_fact_prompt, parse_technical_facts
from project_report.paper.models import (
    CleanedPage,
    CleanedPaper,
    ComposedPrompt,
    ExtractedPage,
    ExtractedPaper,
    ProhibitedPaperMetadata,
    TechnicalFact,
    TechnicalFacts,
)

__all__ = [
    "CleanedPage",
    "CleanedPaper",
    "ComposedPrompt",
    "ExtractedPage",
    "ExtractedPaper",
    "ProhibitedPaperMetadata",
    "TechnicalFact",
    "TechnicalFacts",
    "build_fact_prompt",
    "clean_extracted_paper",
    "clean_pages",
    "extract_pdf",
    "parse_technical_facts",
]
