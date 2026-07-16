from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping
from xml.sax.saxutils import escape, quoteattr

from project_report.paper.models import (
    CleanedPaper,
    ComposedPrompt,
    PaperChunk,
    TechnicalFacts,
)


_ROOT = Path(__file__).resolve().parents[2]
_TASK_PROMPT = _ROOT / "assets" / "prompts" / "tasks" / "paper-distillation.md"
_RESPONSE_SCHEMA = _ROOT / "assets" / "prompts" / "schemas" / "paper-facts.schema.json"


def _load_fact_contract() -> tuple[str, dict[str, Any]]:
    return (
        _TASK_PROMPT.read_text(encoding="utf-8").strip(),
        json.loads(_RESPONSE_SCHEMA.read_text(encoding="utf-8")),
    )


def build_fact_prompt(paper: CleanedPaper) -> ComposedPrompt:
    """Compose the static distillation task with page-delimited source text."""

    system, response_schema = _load_fact_contract()
    page_sections = [
        f"[SOURCE_PAGE {page.page_number}]\n{page.text}\n[/SOURCE_PAGE {page.page_number}]"
        for page in paper.pages
        if page.text.strip()
    ]
    user = "Distill only supported technical facts from the page-aware source below.\n\n" + "\n\n".join(page_sections)
    return ComposedPrompt(system=system, user=user, response_schema=response_schema)


def build_chunk_fact_prompt(chunk: PaperChunk) -> ComposedPrompt:
    """Compose the closed candidate-fact contract for one cleaned chunk."""

    system, response_schema = _load_fact_contract()
    pages = ",".join(str(page) for page in chunk.source_pages)
    user = (
        f"<paper_chunk chunk_id={quoteattr(chunk.chunk_id)} "
        f'chunk_index="{chunk.chunk_index}">\n'
        f"  <source_pages>{pages}</source_pages>\n"
        f"  <text>{escape(chunk.text)}</text>\n"
        "</paper_chunk>"
    )
    return ComposedPrompt(system=system, user=user, response_schema=response_schema)


def parse_technical_facts(response: str | bytes | Mapping[str, Any]) -> TechnicalFacts:
    """Validate a deterministic model response against the runtime fact contract."""

    if isinstance(response, bytes):
        payload: Any = json.loads(response.decode("utf-8"))
    elif isinstance(response, str):
        payload = json.loads(response)
    else:
        payload = dict(response)
    return TechnicalFacts.model_validate(payload)
