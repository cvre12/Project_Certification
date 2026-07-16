from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Sequence

from project_report.paper.chunks import _parse_chunk_id, chunk_cleaned_paper
from project_report.paper.models import (
    CleanedPaper,
    PaperChunkResult,
    PaperIngestionReport,
    ProhibitedPaperMetadata,
    TechnicalFact,
    TechnicalFacts,
)


def _normalized_text(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).split()).casefold()


def _union_sorted(values: Iterable[str]) -> tuple[str, ...]:
    earliest_by_normalized: dict[str, str] = {}
    for value in values:
        normalized = _normalized_text(value)
        if normalized:
            earliest_by_normalized.setdefault(normalized, " ".join(value.split()))
    return tuple(
        sorted(
            earliest_by_normalized.values(),
            key=lambda item: (_normalized_text(item), item),
        )
    )


def _merge_optional(values: Iterable[str | None], *, field_name: str) -> str | None:
    merged = _union_sorted(value for value in values if value is not None)
    if len(merged) > 1:
        raise ValueError(f"conflicting prohibited {field_name} candidates")
    return merged[0] if merged else None


def _fact_sort_key(
    fact: TechnicalFact,
) -> tuple[str, str, str, tuple[int, ...], str, float]:
    return (
        _normalized_text(fact.statement),
        fact.fact_id,
        fact.category.value,
        fact.source_pages,
        fact.statement,
        fact.confidence,
    )


def frozen_report_authority(
    technical_facts: TechnicalFacts,
) -> tuple[frozenset[str], tuple[str, ...], tuple[str, ...]]:
    """Project frozen paper facts into report fact, term, and organization authority."""

    organizations = _union_sorted(technical_facts.prohibited.organizations)
    organization_keys = {_normalized_text(value) for value in organizations}
    technical_terms = _union_sorted(
        term
        for term in technical_facts.technical_terms
        if _normalized_text(term) not in organization_keys
    )
    fact_ids = frozenset(fact.fact_id for fact in technical_facts.facts)
    return fact_ids, technical_terms, organizations


def merge_chunk_facts(
    paper: CleanedPaper,
    candidates: Sequence[PaperChunkResult],
    *,
    max_words: int = 6000,
    overlap_words: int = 200,
) -> tuple[TechnicalFacts, PaperIngestionReport]:
    """Validate candidate chunk results and freeze their deterministic union."""

    if paper.source_sha256 is None:
        raise ValueError("cleaned paper requires source_sha256 before merge")
    if not candidates:
        raise ValueError("at least one chunk candidate is required")

    ordered = tuple(sorted(candidates, key=lambda candidate: candidate.chunk_index))
    chunk_ids = tuple(candidate.chunk_id for candidate in ordered)
    if len(chunk_ids) != len(set(chunk_ids)):
        raise ValueError("duplicate chunk_id candidates are not allowed")
    indexes = tuple(candidate.chunk_index for candidate in ordered)
    if indexes != tuple(range(len(ordered))):
        raise ValueError("one result per contiguous chunk_index is required")

    try:
        identities = tuple(_parse_chunk_id(candidate.chunk_id) for candidate in ordered)
    except ValueError as error:
        raise ValueError("invalid chunk_id candidate") from error
    expected_chunks = chunk_cleaned_paper(
        paper,
        max_words=max_words,
        overlap_words=overlap_words,
    )
    expected_count = len(expected_chunks)
    if any(
        (identity.max_words, identity.overlap_words)
        != (max_words, overlap_words)
        for identity in identities
    ):
        raise ValueError("candidate chunking configuration is not authoritative")
    if any(identity.expected_count != expected_count for identity in identities):
        raise ValueError("candidate expected chunk count does not match reconstruction")
    if any(identity.source_sha256 != paper.source_sha256 for identity in identities):
        raise ValueError("chunk_id source hash does not match cleaned paper")
    if any(
        identity.chunk_index != candidate.chunk_index
        for identity, candidate in zip(identities, ordered, strict=True)
    ):
        raise ValueError("chunk_id index does not match candidate chunk_index")

    if len(ordered) != expected_count:
        raise ValueError(
            f"expected chunk candidate count {len(expected_chunks)}, got {len(ordered)}"
        )
    for expected, candidate in zip(expected_chunks, ordered, strict=True):
        if candidate.chunk_id != expected.chunk_id:
            raise ValueError(
                f"chunk_id does not match expected chunk {expected.chunk_index}"
            )

    accepted: list[TechnicalFact] = []
    seen_statements: set[str] = set()
    duplicate_fact_count = 0
    for candidate, expected_chunk in zip(ordered, expected_chunks, strict=True):
        chunk_pages = frozenset(expected_chunk.source_pages)
        for fact in sorted(candidate.technical_facts, key=_fact_sort_key):
            if not frozenset(fact.source_pages).issubset(chunk_pages):
                raise ValueError(
                    f"fact {fact.fact_id} source page does not belong to chunk "
                    f"{candidate.chunk_index}"
                )
            normalized_statement = _normalized_text(fact.statement)
            if normalized_statement in seen_statements:
                duplicate_fact_count += 1
                continue
            seen_statements.add(normalized_statement)
            accepted.append(fact)

    prohibited_candidates = tuple(candidate.prohibited for candidate in ordered)
    prohibited = ProhibitedPaperMetadata(
        paper_title=_merge_optional(
            (item.paper_title for item in prohibited_candidates),
            field_name="paper_title",
        ),
        authors=_union_sorted(
            value for item in prohibited_candidates for value in item.authors
        ),
        affiliations=_union_sorted(
            value for item in prohibited_candidates for value in item.affiliations
        ),
        organizations=_union_sorted(
            value
            for candidate in ordered
            for value in (
                *candidate.organizations,
                *candidate.prohibited.organizations,
            )
        ),
        doi=_merge_optional(
            (item.doi for item in prohibited_candidates),
            field_name="doi",
        ),
        publication_details=_union_sorted(
            value
            for item in prohibited_candidates
            for value in item.publication_details
        ),
        dates=_union_sorted(
            value for item in prohibited_candidates for value in item.dates
        ),
        references_citations=_union_sorted(
            value
            for item in prohibited_candidates
            for value in item.references_citations
        ),
        patents_ip_identifiers=_union_sorted(
            value
            for item in prohibited_candidates
            for value in item.patents_ip_identifiers
        ),
        formulas_equations=_union_sorted(
            value
            for item in prohibited_candidates
            for value in item.formulas_equations
        ),
        figure_table_content_captions=_union_sorted(
            value
            for item in prohibited_candidates
            for value in item.figure_table_content_captions
        ),
    )
    organization_keys = {
        _normalized_text(organization) for organization in prohibited.organizations
    }
    technical_terms = _union_sorted(
        term
        for candidate in ordered
        for term in candidate.technical_terms
        if _normalized_text(term) not in organization_keys
    )
    facts = TechnicalFacts(
        facts=tuple(accepted),
        technical_terms=technical_terms,
        prohibited=prohibited,
    )
    report = PaperIngestionReport(
        source_sha256=paper.source_sha256,
        chunk_count=len(expected_chunks),
        candidate_count=len(candidates),
        accepted_fact_count=len(accepted),
        duplicate_fact_count=duplicate_fact_count,
    )
    return facts, report
