import json
from pathlib import Path

import fitz
import pytest
from pydantic import ValidationError

import project_report.paper as paper_api
from project_report.errors import PdfExtractionError
from project_report.paper.clean import clean_extracted_paper
from project_report.paper.chunks import chunk_cleaned_paper
from project_report.paper.extract import extract_pdf
from project_report.paper.facts import (
    build_chunk_fact_prompt,
    parse_technical_facts,
)
from project_report.paper.models import (
    CleanedPage,
    CleanedPaper,
    TechnicalFacts,
)


def sample_fact_payload() -> dict[str, object]:
    return {
        "facts": [
            {
                "fact_id": "fact-001",
                "category": "technical_domain",
                "statement": "The system applies robust optimization to energy dispatch.",
                "source_pages": [1],
                "confidence": 0.98,
                "allowed_for_report": True,
            },
            {
                "fact_id": "fact-002",
                "category": "measurable_findings",
                "statement": "The reported evaluation reduced peak demand by 12 percent.",
                "source_pages": [4, 5],
                "confidence": 0.91,
                "allowed_for_report": True,
            },
        ],
        "technical_terms": ["robust optimization", "energy dispatch"],
        "prohibited": {
            "paper_title": "A Paper Title",
            "authors": ["A. Researcher"],
            "affiliations": ["Example University"],
            "organizations": ["Example University"],
            "doi": "10.0000/example",
            "publication_details": ["Example Journal"],
            "dates": ["2024"],
            "references_citations": ["[1] Prior work"],
            "patents_ip_identifiers": [],
            "formulas_equations": ["x = y + z"],
            "figure_table_content_captions": ["Figure 1. Architecture"],
        },
    }


def test_extract_pdf_preserves_pages_path_and_frozen_hash(tmp_path: Path) -> None:
    pdf_path = tmp_path / "paper.pdf"
    document = fitz.open()
    first = document.new_page()
    first.insert_text((72, 72), "First page method")
    second = document.new_page()
    second.insert_text((72, 72), "Second page validation")
    document.save(pdf_path)
    document.close()

    paper = extract_pdf(pdf_path)

    assert paper.source_path == pdf_path
    assert len(paper.source_sha256) == 64
    assert [page.page_number for page in paper.pages] == [1, 2]
    assert "First page method" in paper.pages[0].text
    assert "Second page validation" in paper.pages[1].text


def test_extract_pdf_rejects_pdf_without_text_layer(tmp_path: Path) -> None:
    pdf_path = tmp_path / "scanned.pdf"
    document = fitz.open()
    document.new_page()
    document.save(pdf_path)
    document.close()

    with pytest.raises(PdfExtractionError, match="text layer.*OCR"):
        extract_pdf(pdf_path)


def test_fact_schema_separates_forbidden_metadata() -> None:
    facts = TechnicalFacts.model_validate(sample_fact_payload())

    assert facts.technical_terms == ("robust optimization", "energy dispatch")
    assert facts.prohibited.paper_title
    assert facts.prohibited.organizations == ("Example University",)
    assert all(item.allowed_for_report for item in facts.facts)
    assert facts.facts[1].source_pages == (4, 5)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("category", "paper_title"),
        ("source_pages", []),
        ("allowed_for_report", False),
    ],
)
def test_fact_schema_rejects_unreportable_claims(field: str, value: object) -> None:
    payload = sample_fact_payload()
    payload["facts"][0][field] = value  # type: ignore[index]

    with pytest.raises(ValidationError):
        TechnicalFacts.model_validate(payload)


def test_fact_schema_rejects_duplicate_fact_ids() -> None:
    payload = sample_fact_payload()
    payload["facts"][1]["fact_id"] = "fact-001"  # type: ignore[index]

    with pytest.raises(ValidationError, match="fact_id"):
        TechnicalFacts.model_validate(payload)


def test_runtime_contract_requires_every_explicit_prohibited_field() -> None:
    payload = sample_fact_payload()
    del payload["prohibited"]["doi"]  # type: ignore[index]

    with pytest.raises(ValidationError, match="doi"):
        TechnicalFacts.model_validate(payload)


@pytest.mark.parametrize(
    ("field_path", "field"),
    [
        (("technical_terms",), "technical_terms"),
        (("prohibited", "organizations"), "organizations"),
    ],
)
def test_runtime_contract_requires_new_candidate_fields(
    field_path: tuple[str, ...], field: str
) -> None:
    payload = sample_fact_payload()
    target = payload
    for part in field_path[:-1]:
        target = target[part]  # type: ignore[assignment,index]
    del target[field_path[-1]]  # type: ignore[attr-defined,index]

    with pytest.raises(ValidationError, match=field):
        TechnicalFacts.model_validate(payload)


def test_static_schema_matches_new_closed_runtime_fields() -> None:
    schema_path = (
        Path(__file__).resolve().parents[2]
        / "assets"
        / "prompts"
        / "schemas"
        / "paper-facts.schema.json"
    )
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"facts", "technical_terms", "prohibited"}
    assert set(schema["properties"]) == {"facts", "technical_terms", "prohibited"}
    prohibited = schema["properties"]["prohibited"]
    assert prohibited["additionalProperties"] is False
    assert "organizations" in prohibited["required"]
    assert "organizations" in prohibited["properties"]


def test_public_api_exposes_no_whole_paper_fact_prompt() -> None:
    assert not hasattr(paper_api, "build_fact_prompt")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("source_pages", ["1"]),
        ("confidence", "0.98"),
        ("allowed_for_report", 1),
    ],
)
def test_runtime_contract_rejects_json_type_coercion(field: str, value: object) -> None:
    payload = sample_fact_payload()
    payload["facts"][0][field] = value  # type: ignore[index]

    with pytest.raises(ValidationError):
        TechnicalFacts.model_validate(payload)


def test_prompt_is_static_page_aware_and_excludes_prohibited_material() -> None:
    paper = CleanedPaper(
        source_path=Path("paper.pdf"),
        source_sha256="b" * 64,
        pages=(
            CleanedPage(page_number=2, text="A supported technical method."),
            CleanedPage(page_number=5, text="An explicitly measured result."),
        ),
    )

    chunk = chunk_cleaned_paper(paper, max_words=20, overlap_words=0)[0]
    prompt = build_chunk_fact_prompt(chunk)

    assert prompt.system == """<paper_distillation_task>
  <source_scope>One cleaned, page-aware paper chunk.</source_scope>
  <allowed_output>Technical facts, technical terms, and prohibited metadata.</allowed_output>
  <forbidden_output>Report prose, layout instructions, inferred organizations, and Humanizer output.</forbidden_output>
  <provenance_rule>Every accepted fact requires source pages from this chunk.</provenance_rule>
  <response_contract>Return only the supplied JSON Schema.</response_contract>
</paper_distillation_task>"""
    assert "<source_pages>2,5</source_pages>" in prompt.user
    assert prompt.response_schema["title"] == "PaperTechnicalFacts"

    with pytest.raises(AttributeError):
        build_chunk_fact_prompt(paper)  # type: ignore[arg-type]


def test_chunk_fact_prompt_uses_only_cleaned_candidate_chunk() -> None:
    paper = CleanedPaper(
        source_path=Path("paper.pdf"),
        source_sha256="c" * 64,
        pages=(
            CleanedPage(page_number=1, text="A <traceable> controller method."),
        ),
    )
    chunk = chunk_cleaned_paper(paper, max_words=20, overlap_words=0)[0]

    prompt = build_chunk_fact_prompt(chunk)

    assert f'<paper_chunk chunk_id="{chunk.chunk_id}" chunk_index="0">' in prompt.user
    assert "<source_pages>1</source_pages>" in prompt.user
    assert "A &lt;traceable&gt; controller method." in prompt.user
    assert "paper.pdf" not in prompt.user
    assert prompt.response_schema["required"] == [
        "facts",
        "technical_terms",
        "prohibited",
    ]


def test_fake_model_response_is_schema_validated_without_network() -> None:
    response = json.dumps(sample_fact_payload())

    facts = parse_technical_facts(response)

    assert [fact.fact_id for fact in facts.facts] == ["fact-001", "fact-002"]


def test_cleaned_extracted_paper_can_feed_chunk_fact_prompt(tmp_path: Path) -> None:
    pdf_path = tmp_path / "paper.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "A traceable validation method.")
    document.save(pdf_path)
    document.close()

    paper = clean_extracted_paper(extract_pdf(pdf_path))
    prompt = build_chunk_fact_prompt(chunk_cleaned_paper(paper)[0])

    assert "A traceable validation method." in prompt.user
    assert "<source_pages>1</source_pages>" in prompt.user
