from pathlib import Path

import pytest

from project_report.paper.chunks import chunk_cleaned_paper
from project_report.paper.ingestion import merge_chunk_facts
from project_report.paper.models import (
    CleanedPage,
    CleanedPaper,
    PaperChunk,
    PaperChunkResult,
    ProhibitedPaperMetadata,
    TechnicalFact,
)


def sample_cleaned_paper() -> CleanedPaper:
    return CleanedPaper(
        source_path=Path("paper.pdf"),
        source_sha256="a" * 64,
        pages=(
            CleanedPage(page_number=1, text="Finite Element Analysis validates the controller boundary."),
            CleanedPage(page_number=2, text="Eastlake Research Institute authored the source paper."),
        ),
    )


def empty_prohibited(*, organizations: tuple[str, ...] = ()) -> ProhibitedPaperMetadata:
    return ProhibitedPaperMetadata(
        paper_title=None,
        authors=(),
        affiliations=(),
        organizations=organizations,
        doi=None,
        publication_details=(),
        dates=(),
        references_citations=(),
        patents_ip_identifiers=(),
        formulas_equations=(),
        figure_table_content_captions=(),
    )


def sample_chunk_results(chunks: tuple[PaperChunk, ...]) -> tuple[PaperChunkResult, ...]:
    return tuple(
        PaperChunkResult(
            chunk_id=chunk.chunk_id,
            chunk_index=chunk.chunk_index,
            technical_facts=(
                TechnicalFact(
                    fact_id=f"fact-{chunk.chunk_index}",
                    category="methods",
                    statement="Finite Element Analysis validates the controller boundary.",
                    source_pages=(chunk.source_pages[0],),
                    confidence=1.0,
                    allowed_for_report=True,
                ),
            ),
            technical_terms=("Finite Element Analysis",),
            organizations=("Eastlake Research Institute",),
            prohibited=empty_prohibited(
                organizations=("Eastlake Research Institute",)
            ),
        )
        for chunk in chunks
    )


def test_merge_separates_technical_terms_and_organizations() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    facts, report = merge_chunk_facts(paper, sample_chunk_results(chunks))
    assert "Finite Element Analysis" in facts.technical_terms
    assert "Eastlake Research Institute" in facts.prohibited.organizations
    assert all(fact.allowed_for_report is True for fact in facts.facts)
    assert tuple(fact.fact_id for fact in facts.facts) == ("fact-0",)
    assert report.candidate_count == 2
    assert report.accepted_fact_count == 1
    assert report.duplicate_fact_count == 1


def test_merge_sorts_candidates_and_unions_candidate_metadata() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, second = sample_chunk_results(chunks)
    first = first.model_copy(
        update={
            "technical_terms": ("Finite Element Analysis", "controller"),
            "prohibited": empty_prohibited(
                organizations=("Eastlake Research Institute",)
            ).model_copy(update={"authors": ("A. Researcher",)}),
        }
    )
    second = second.model_copy(
        update={
            "technical_terms": ("boundary", "Finite Element Analysis"),
            "prohibited": empty_prohibited(
                organizations=("Eastlake Research Institute",)
            ).model_copy(update={"affiliations": ("Example Laboratory",)}),
        }
    )

    facts, _ = merge_chunk_facts(paper, (second, first))

    assert facts.technical_terms == (
        "boundary",
        "controller",
        "Finite Element Analysis",
    )
    assert facts.prohibited.authors == ("A. Researcher",)
    assert facts.prohibited.affiliations == ("Example Laboratory",)
    assert facts.prohibited.organizations == ("Eastlake Research Institute",)


def test_merge_removes_organizations_from_technical_terms() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, second = sample_chunk_results(chunks)
    first = first.model_copy(
        update={
            "technical_terms": (
                "Finite Element Analysis",
                "Eastlake Research Institute",
            )
        }
    )

    facts, _ = merge_chunk_facts(paper, (first, second))

    assert "Finite Element Analysis" in facts.technical_terms
    assert "Eastlake Research Institute" not in facts.technical_terms
    assert "Eastlake Research Institute" in facts.prohibited.organizations


def test_merge_rejects_duplicate_chunk_ids() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, second = sample_chunk_results(chunks)
    duplicate = second.model_copy(update={"chunk_id": first.chunk_id})

    with pytest.raises(ValueError, match="duplicate chunk_id"):
        merge_chunk_facts(paper, (first, duplicate))


def test_merge_rejects_fact_page_outside_its_chunk() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, second = sample_chunk_results(chunks)
    invalid_fact = second.technical_facts[0].model_copy(update={"source_pages": (1,)})
    invalid = second.model_copy(update={"technical_facts": (invalid_fact,)})

    with pytest.raises(ValueError, match="source page.*chunk"):
        merge_chunk_facts(paper, (first, invalid))


def test_merge_rejects_missing_chunk_candidate() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, _ = sample_chunk_results(chunks)

    with pytest.raises(ValueError, match="expected chunk"):
        merge_chunk_facts(paper, (first,))


def test_merge_rejects_forged_chunk_id() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, second = sample_chunk_results(chunks)
    forged_id = first.chunk_id.rsplit(":", 1)[0] + ":" + "b" * 64
    forged = first.model_copy(update={"chunk_id": forged_id})

    with pytest.raises(ValueError, match="chunk_id"):
        merge_chunk_facts(paper, (forged, second))


def test_merge_rejects_mixed_chunking_configuration() -> None:
    paper = sample_cleaned_paper()
    first_config = sample_chunk_results(
        chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    )
    second_config = sample_chunk_results(
        chunk_cleaned_paper(paper, max_words=10, overlap_words=1)
    )

    with pytest.raises(ValueError, match="chunking configuration"):
        merge_chunk_facts(paper, (first_config[0], second_config[1]))
