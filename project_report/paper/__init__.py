"""Page-aware paper extraction, cleaning, and technical-fact contracts."""

from project_report.paper.clean import clean_extracted_paper, clean_pages
from project_report.paper.chunks import chunk_cleaned_paper
from project_report.paper.extract import extract_pdf
from project_report.paper.facts import (
    build_chunk_fact_prompt,
    build_fact_prompt,
    parse_technical_facts,
)
from project_report.paper.ingestion import merge_chunk_facts
from project_report.paper.models import (
    CleanedPage,
    CleanedPaper,
    ComposedPrompt,
    ExtractedPage,
    ExtractedPaper,
    PaperChunk,
    PaperChunkResult,
    PaperIngestionReport,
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
    "PaperChunk",
    "PaperChunkResult",
    "PaperIngestionReport",
    "ProhibitedPaperMetadata",
    "TechnicalFact",
    "TechnicalFacts",
    "build_chunk_fact_prompt",
    "build_fact_prompt",
    "chunk_cleaned_paper",
    "clean_extracted_paper",
    "clean_pages",
    "extract_pdf",
    "merge_chunk_facts",
    "parse_technical_facts",
]
