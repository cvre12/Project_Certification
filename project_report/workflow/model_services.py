from __future__ import annotations

from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Protocol
from urllib.parse import quote

from project_report.paper.chunks import _parse_chunk_id, chunk_cleaned_paper
from project_report.paper.facts import build_chunk_fact_prompt, parse_technical_facts
from project_report.paper.ingestion import merge_chunk_facts
from project_report.paper.models import (
    CleanedPaper,
    ComposedPrompt,
    PaperChunk,
    PaperChunkResult,
    TechnicalFacts,
)
from project_report.workflow.artifacts import ArtifactStore


_MAX_WORDS = 6000
_OVERLAP_WORDS = 200


class PaperDistillationClient(Protocol):
    def generate(self, prompt: ComposedPrompt) -> str: ...


def _candidate_artifact_path(chunk_id: str) -> Path:
    safe_chunk_id = quote(chunk_id, safe="")
    return Path("paper") / "chunks" / f"{safe_chunk_id}-candidate.json"


def _validate_chunks(paper: CleanedPaper, chunks: tuple[PaperChunk, ...]) -> None:
    if not chunks:
        raise ValueError("cleaned paper must produce at least one chunk")
    if tuple(chunk.chunk_index for chunk in chunks) != tuple(range(len(chunks))):
        raise ValueError("paper chunks must have contiguous authoritative indexes")
    chunk_ids = tuple(chunk.chunk_id for chunk in chunks)
    if len(chunk_ids) != len(set(chunk_ids)):
        raise ValueError("paper chunks must have unique chunk_id values")
    candidate_paths = tuple(_candidate_artifact_path(chunk_id) for chunk_id in chunk_ids)
    if len(candidate_paths) != len(set(candidate_paths)):
        raise ValueError("paper chunks resolve to duplicate candidate artifact paths")

    for chunk in chunks:
        identity = _parse_chunk_id(chunk.chunk_id)
        if (
            identity.source_sha256 != paper.source_sha256
            or identity.source_sha256 != chunk.source_sha256
            or identity.max_words != _MAX_WORDS
            or identity.overlap_words != _OVERLAP_WORDS
            or identity.expected_count != len(chunks)
            or identity.chunk_index != chunk.chunk_index
            or identity.source_pages != chunk.source_pages
        ):
            raise ValueError("paper chunk identity is not authoritative")


def _attempt_payload(
    chunk: PaperChunk,
    *,
    response: str | None = None,
    error: Exception | None = None,
) -> Mapping[str, object]:
    payload: dict[str, object] = {
        "chunk_id": chunk.chunk_id,
        "chunk_index": chunk.chunk_index,
    }
    if response is not None:
        payload["response"] = response
    if error is not None:
        payload["error"] = {
            "message": str(error),
            "type": type(error).__name__,
        }
    return payload


def _distill_chunk(
    chunk: PaperChunk,
    *,
    client: PaperDistillationClient,
    artifact_store: ArtifactStore,
) -> PaperChunkResult:
    prompt = build_chunk_fact_prompt(chunk)
    candidate_path = _candidate_artifact_path(chunk.chunk_id)
    try:
        response = client.generate(prompt)
    except Exception as error:
        artifact_store.write_json(
            candidate_path,
            _attempt_payload(chunk, error=error),
        )
        raise

    if not isinstance(response, str):
        error = TypeError("paper distillation client response must be a string")
        artifact_store.write_json(
            candidate_path,
            _attempt_payload(chunk, error=error),
        )
        raise error

    artifact_store.write_json(
        candidate_path,
        _attempt_payload(chunk, response=response),
    )
    technical_facts = parse_technical_facts(response)
    return PaperChunkResult(
        chunk_id=chunk.chunk_id,
        chunk_index=chunk.chunk_index,
        technical_facts=technical_facts.facts,
        technical_terms=technical_facts.technical_terms,
        organizations=technical_facts.prohibited.organizations,
        prohibited=technical_facts.prohibited,
    )


def distill_paper(
    paper: CleanedPaper,
    *,
    client: PaperDistillationClient,
    artifact_store: ArtifactStore,
    max_workers: int = 4,
) -> TechnicalFacts:
    """Distill bounded cleaned chunks and publish one validated frozen fact set."""

    if isinstance(max_workers, bool) or not isinstance(max_workers, int):
        raise TypeError("max_workers must be a positive integer")
    if max_workers <= 0:
        raise ValueError("max_workers must be a positive integer")

    chunks = chunk_cleaned_paper(
        paper,
        max_words=_MAX_WORDS,
        overlap_words=_OVERLAP_WORDS,
    )
    _validate_chunks(paper, chunks)

    results_by_index: dict[int, PaperChunkResult] = {}
    failures_by_index: dict[int, Exception] = {}
    worker_count = min(max_workers, len(chunks))
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        futures = {
            executor.submit(
                _distill_chunk,
                chunk,
                client=client,
                artifact_store=artifact_store,
            ): chunk.chunk_index
            for chunk in chunks
        }
        for future in as_completed(futures):
            chunk_index = futures[future]
            try:
                result = future.result()
            except Exception as error:
                failures_by_index[chunk_index] = error
            else:
                if result.chunk_index != chunk_index:
                    failures_by_index[chunk_index] = ValueError(
                        "paper chunk result index does not match its request"
                    )
                elif result.chunk_id != chunks[chunk_index].chunk_id:
                    failures_by_index[chunk_index] = ValueError(
                        "paper chunk result uses a forged chunk_id"
                    )
                elif chunk_index in results_by_index:
                    failures_by_index[chunk_index] = ValueError(
                        "paper chunk produced a duplicate result"
                    )
                else:
                    results_by_index[chunk_index] = result

    if failures_by_index:
        raise failures_by_index[min(failures_by_index)]
    expected_indexes = set(range(len(chunks)))
    if set(results_by_index) != expected_indexes:
        raise ValueError("paper distillation produced missing or extra chunk results")

    ordered_results = tuple(results_by_index[index] for index in range(len(chunks)))
    technical_facts, report = merge_chunk_facts(
        paper,
        ordered_results,
        max_words=_MAX_WORDS,
        overlap_words=_OVERLAP_WORDS,
    )
    artifact_store.write_json_batch(
        {
            "paper/technical-facts.json": technical_facts,
            "paper/prohibited-metadata.json": technical_facts.prohibited,
            "paper/extraction-report.json": report,
        }
    )
    return technical_facts


__all__ = ["PaperDistillationClient", "distill_paper"]
