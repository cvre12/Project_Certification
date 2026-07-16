import json
from pathlib import Path

import fitz
import pytest
from pydantic import ValidationError

from project_report.errors import PdfExtractionError
from project_report.paper.clean import clean_extracted_paper
from project_report.paper.extract import extract_pdf
from project_report.paper.facts import build_fact_prompt, parse_technical_facts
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
        "prohibited": {
            "paper_title": "A Paper Title",
            "authors": ["A. Researcher"],
            "affiliations": ["Example University"],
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

    assert facts.prohibited.paper_title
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

    prompt = build_fact_prompt(paper)

    assert "1766481043855" in prompt.system
    assert "technical_domain" in prompt.system
    assert "business_value_candidates" in prompt.system
    assert "Never infer authorship" in prompt.system
    assert "formulas" in prompt.system
    assert "figures" in prompt.system
    assert "tables" in prompt.system
    assert "citations" in prompt.system
    assert "patents" in prompt.system
    assert "publication metadata" in prompt.system
    assert "[SOURCE_PAGE 2]" in prompt.user
    assert "[SOURCE_PAGE 5]" in prompt.user
    assert prompt.response_schema["title"] == "PaperTechnicalFacts"


def test_fake_model_response_is_schema_validated_without_network() -> None:
    response = json.dumps(sample_fact_payload())

    facts = parse_technical_facts(response)

    assert [fact.fact_id for fact in facts.facts] == ["fact-001", "fact-002"]


def test_cleaned_extracted_paper_can_feed_fact_prompt(tmp_path: Path) -> None:
    pdf_path = tmp_path / "paper.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "A traceable validation method.")
    document.save(pdf_path)
    document.close()

    prompt = build_fact_prompt(clean_extracted_paper(extract_pdf(pdf_path)))

    assert "A traceable validation method." in prompt.user
    assert "[SOURCE_PAGE 1]" in prompt.user
