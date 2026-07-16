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
from project_report.models.input import ReportRequest, WordBudget
from project_report.report import generate as report_generate
from project_report.writing_strategy.models import (
    WritingStrategy,
    WritingStrategySelection,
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
    facts, report = merge_chunk_facts(
        paper,
        sample_chunk_results(chunks),
        max_words=12,
        overlap_words=2,
    )
    assert "Finite Element Analysis" in facts.technical_terms
    assert "Eastlake Research Institute" in facts.prohibited.organizations
    assert all(fact.allowed_for_report is True for fact in facts.facts)
    assert tuple(fact.fact_id for fact in facts.facts) == ("fact-0",)
    assert report.candidate_count == 2
    assert report.accepted_fact_count == 1
    assert report.duplicate_fact_count == 1


def test_merged_frozen_authority_feeds_report_validation_context() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    facts, _ = merge_chunk_facts(
        paper,
        sample_chunk_results(chunks),
        max_words=12,
        overlap_words=2,
    )
    request = ReportRequest(
        name="Iris Vale",
        organization="Northbridge Systems",
        position="Research Lead",
        work_content="Applied research and system validation.",
        team_position=1,
        total_words=120,
        pdf_path=Path("paper.pdf"),
    )
    budget = WordBudget(
        total=120,
        executive_summary=20,
        background_goals=30,
        team=10,
        technical_solution=30,
        outcomes=20,
        conclusion=10,
    )
    strategy = WritingStrategy(
        strategy_id="technical_solution_001",
        source_node="17683823302440",
        source_index=1,
        prompt_instruction="Use a continuous technical flow.",
        table_mode="forbidden",
        table_count=0,
        numbering_mode="forbidden",
        structure_family="continuous_flow",
    )
    strategies = WritingStrategySelection(
        background_goal=strategy,
        goal_presentation=strategy,
        technical_solution=strategy,
        outcomes=strategy,
    )

    context = report_generate.validation_context_from_frozen_inputs(
        request=request,
        budget=budget,
        strategies=strategies,
        technical_facts=facts,
    )

    assert context.allowed_fact_ids == frozenset({"fact-0"})
    assert context.allowed_technical_terms == ("Finite Element Analysis",)
    assert context.forbidden_source_fragments == (
        "Eastlake Research Institute",
    )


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

    facts, _ = merge_chunk_facts(
        paper,
        (second, first),
        max_words=12,
        overlap_words=2,
    )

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

    facts, _ = merge_chunk_facts(
        paper,
        (first, second),
        max_words=12,
        overlap_words=2,
    )

    assert "Finite Element Analysis" in facts.technical_terms
    assert "Eastlake Research Institute" not in facts.technical_terms
    assert "Eastlake Research Institute" in facts.prohibited.organizations


@pytest.mark.parametrize(
    ("organization", "technical_term"),
    (
        (
            "Eastlake Research Institute",
            "\uff25\uff41\uff53\uff54\uff4c\uff41\uff4b\uff45 Research Institute",
        ),
        ("Caf\u00e9 Systems", "Cafe\u0301 Systems"),
    ),
)
def test_merge_removes_nfkc_equivalent_organizations_from_technical_terms(
    organization: str,
    technical_term: str,
) -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, second = sample_chunk_results(chunks)
    first = first.model_copy(
        update={
            "technical_terms": (technical_term,),
            "organizations": (organization,),
            "prohibited": empty_prohibited(organizations=(organization,)),
        }
    )
    second = second.model_copy(
        update={
            "technical_terms": (),
            "organizations": (),
            "prohibited": empty_prohibited(),
        }
    )

    facts, _ = merge_chunk_facts(
        paper,
        (first, second),
        max_words=12,
        overlap_words=2,
    )

    assert facts.technical_terms == ()
    assert facts.prohibited.organizations == (organization,)


def test_merge_rejects_duplicate_chunk_ids() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, second = sample_chunk_results(chunks)
    duplicate = second.model_copy(update={"chunk_id": first.chunk_id})

    with pytest.raises(ValueError, match="duplicate chunk_id"):
        merge_chunk_facts(
            paper,
            (first, duplicate),
            max_words=12,
            overlap_words=2,
        )


def test_merge_rejects_fact_page_outside_its_chunk() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, second = sample_chunk_results(chunks)
    invalid_fact = second.technical_facts[0].model_copy(update={"source_pages": (1,)})
    invalid = second.model_copy(update={"technical_facts": (invalid_fact,)})

    with pytest.raises(ValueError, match="source page.*chunk"):
        merge_chunk_facts(
            paper,
            (first, invalid),
            max_words=12,
            overlap_words=2,
        )


def test_merge_rejects_missing_chunk_candidate() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, _ = sample_chunk_results(chunks)

    with pytest.raises(ValueError, match="expected chunk"):
        merge_chunk_facts(
            paper,
            (first,),
            max_words=12,
            overlap_words=2,
        )


def test_merge_rejects_forged_chunk_id() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, second = sample_chunk_results(chunks)
    forged_id = first.chunk_id.rsplit(":", 1)[0] + ":" + "b" * 64
    forged = first.model_copy(update={"chunk_id": forged_id})

    with pytest.raises(ValueError, match="chunk_id"):
        merge_chunk_facts(
            paper,
            (forged, second),
            max_words=12,
            overlap_words=2,
        )


def test_merge_rejects_mixed_chunking_configuration() -> None:
    paper = sample_cleaned_paper()
    first_config = sample_chunk_results(
        chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    )
    second_config = sample_chunk_results(
        chunk_cleaned_paper(paper, max_words=10, overlap_words=1)
    )

    with pytest.raises(ValueError, match="chunking configuration"):
        merge_chunk_facts(
            paper,
            (first_config[0], second_config[1]),
            max_words=12,
            overlap_words=2,
        )


def test_default_merge_rejects_complete_candidate_owned_alternative_config() -> None:
    paper = sample_cleaned_paper()
    alternative = sample_chunk_results(
        chunk_cleaned_paper(paper, max_words=3, overlap_words=0)
    )

    with pytest.raises(ValueError, match="chunking configuration"):
        merge_chunk_facts(paper, alternative)


def test_merge_accepts_complete_set_for_explicit_python_owned_config() -> None:
    paper = sample_cleaned_paper()
    alternative = sample_chunk_results(
        chunk_cleaned_paper(paper, max_words=3, overlap_words=0)
    )

    _, report = merge_chunk_facts(
        paper,
        alternative,
        max_words=3,
        overlap_words=0,
    )

    assert report.chunk_count == len(alternative)
    assert report.candidate_count == len(alternative)


def test_merge_fact_output_is_independent_of_candidate_tuple_order() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, second = sample_chunk_results(chunks)
    alpha = TechnicalFact(
        fact_id="fact-alpha",
        category="methods",
        statement="Alpha controller validation is traceable.",
        source_pages=(1,),
        confidence=0.8,
        allowed_for_report=True,
    )
    zulu = TechnicalFact(
        fact_id="fact-zulu",
        category="constraints",
        statement="Zulu boundary evidence is constrained.",
        source_pages=(1,),
        confidence=0.9,
        allowed_for_report=True,
    )
    second = second.model_copy(update={"technical_facts": ()})
    forward = first.model_copy(update={"technical_facts": (zulu, alpha)})
    reverse = first.model_copy(update={"technical_facts": (alpha, zulu)})

    forward_facts, forward_report = merge_chunk_facts(
        paper,
        (forward, second),
        max_words=12,
        overlap_words=2,
    )
    reverse_facts, reverse_report = merge_chunk_facts(
        paper,
        (reverse, second),
        max_words=12,
        overlap_words=2,
    )

    assert forward_facts.model_dump(mode="json") == reverse_facts.model_dump(
        mode="json"
    )
    assert forward_report.model_dump(mode="json") == reverse_report.model_dump(
        mode="json"
    )
    assert tuple(fact.fact_id for fact in forward_facts.facts) == (
        "fact-alpha",
        "fact-zulu",
    )


def test_same_chunk_duplicate_statement_uses_fact_id_tie_break() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    first, second = sample_chunk_results(chunks)
    later_id = TechnicalFact(
        fact_id="fact-zulu",
        category="methods",
        statement="Finite Element Analysis validates the controller boundary.",
        source_pages=(1,),
        confidence=1.0,
        allowed_for_report=True,
    )
    earlier_id = TechnicalFact(
        fact_id="fact-alpha",
        category="methods",
        statement="  finite   element analysis validates the controller boundary.  ",
        source_pages=(1,),
        confidence=1.0,
        allowed_for_report=True,
    )
    first = first.model_copy(update={"technical_facts": (later_id, earlier_id)})
    second = second.model_copy(update={"technical_facts": ()})

    facts, report = merge_chunk_facts(
        paper,
        (first, second),
        max_words=12,
        overlap_words=2,
    )

    assert tuple(fact.fact_id for fact in facts.facts) == ("fact-alpha",)
    assert report.accepted_fact_count == 1
    assert report.duplicate_fact_count == 1
