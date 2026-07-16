from pathlib import Path

import pytest

from project_report.paper.clean import clean_extracted_paper, clean_pages
from project_report.paper.models import ExtractedPage, ExtractedPaper


def test_cleaner_removes_repeated_headers_and_dehyphenates() -> None:
    pages = [
        "JOURNAL HEADER\nA robust optimiza-\ntion method.\nCONFIDENTIAL",
        "JOURNAL HEADER\nThe method improves stability.\nCONFIDENTIAL",
    ]

    cleaned = clean_pages(pages)

    assert "JOURNAL HEADER" not in cleaned
    assert "CONFIDENTIAL" not in cleaned
    assert "optimization" in cleaned


def test_cleaner_removes_repeated_footers_line_numbers_and_soft_hyphens() -> None:
    pages = [
        "Study context\nMethod details\nSystem design\n12\ninter\u00adoperable systems\nResults\nConclusion\nPage 1 of 2",
        "Validation context\nEvaluation details\nTest design\n13\nremain traceable\nFindings\nConstraints\nPage 2 of 2",
    ]

    cleaned = clean_pages(pages)

    assert "Page 1 of 2" not in cleaned
    assert "Page 2 of 2" not in cleaned
    assert "\n12\n" not in f"\n{cleaned}\n"
    assert "\n13\n" not in f"\n{cleaned}\n"
    assert "interoperable systems" in cleaned


def test_cleaner_preserves_unique_standalone_measurements_and_identifiers() -> None:
    pages = [
        "12\nMeasurement context\nMethod details\nObserved value\nSamples were recorded.\nResults\nConclusion",
        "2024\nDeployment context\nSystem details\nCalendar value\nThe deployment year was recorded.\nResults\nConclusion",
        "9001\nCompliance context\nControl details\nTechnical identifier\nThe standard identifier was recorded.\nResults\nConclusion",
    ]

    cleaned = clean_pages(pages)

    assert "12" in cleaned
    assert "2024" in cleaned
    assert "9001" in cleaned


def test_cleaner_preserves_identical_numeric_evidence_at_top_boundary() -> None:
    pages = [
        "2024\nAlpha context\nAlpha method\nAlpha evidence\nAlpha result\nAlpha constraint\nAlpha close",
        "2024\nBeta context\nBeta method\nBeta evidence\nBeta result\nBeta constraint\nBeta close",
    ]

    cleaned = clean_pages(pages)

    assert cleaned.split().count("2024") == 2


def test_cleaner_preserves_identical_numeric_evidence_at_bottom_boundary() -> None:
    pages = [
        "Alpha context\nAlpha method\nAlpha evidence\nAlpha result\nAlpha constraint\nAlpha close\n42",
        "Beta context\nBeta method\nBeta evidence\nBeta result\nBeta constraint\nBeta close\n42",
    ]

    cleaned = clean_pages(pages)

    assert cleaned.split().count("42") == 2


def test_cleaner_preserves_identical_long_numeric_evidence_at_top_boundary() -> None:
    pages = [
        "12345\nAlpha context\nAlpha method\nAlpha evidence\nAlpha result\nAlpha constraint\nAlpha close",
        "12345\nBeta context\nBeta method\nBeta evidence\nBeta result\nBeta constraint\nBeta close",
    ]

    cleaned = clean_pages(pages)

    assert cleaned.split().count("12345") == 2


def test_cleaner_preserves_identical_long_numeric_evidence_at_bottom_boundary() -> None:
    pages = [
        "Alpha context\nAlpha method\nAlpha evidence\nAlpha result\nAlpha constraint\nAlpha close\n12345",
        "Beta context\nBeta method\nBeta evidence\nBeta result\nBeta constraint\nBeta close\n12345",
    ]

    cleaned = clean_pages(pages)

    assert cleaned.split().count("12345") == 2


def test_cleaner_preserves_numeric_bearing_efficiency_at_top_boundary() -> None:
    pages = [
        "Efficiency 95 percent\nAlpha context\nAlpha method\nAlpha evidence\nAlpha result\nAlpha constraint\nAlpha close",
        "Efficiency 96 percent\nBeta context\nBeta method\nBeta evidence\nBeta result\nBeta constraint\nBeta close",
    ]

    cleaned = clean_pages(pages)

    assert "Efficiency 95 percent" in cleaned
    assert "Efficiency 96 percent" in cleaned


def test_cleaner_preserves_numeric_bearing_metadata_at_bottom_boundary() -> None:
    pages = [
        "Alpha context\nAlpha method\nAlpha evidence\nAlpha result\nExperiment 1\nYear 2024\nIdentifier 9001",
        "Beta context\nBeta method\nBeta evidence\nBeta result\nExperiment 2\nYear 2025\nIdentifier 9002",
    ]

    cleaned = clean_pages(pages)

    assert "Experiment 1" in cleaned
    assert "Experiment 2" in cleaned
    assert "Year 2024" in cleaned
    assert "Year 2025" in cleaned
    assert "Identifier 9001" in cleaned
    assert "Identifier 9002" in cleaned


def test_cleaner_removes_standalone_boundary_pagination_separately() -> None:
    pages = [
        "Alpha heading\nAlpha context\nAlpha method\nAlpha evidence\nAlpha result\nAlpha conclusion\n1",
        "Beta heading\nBeta context\nBeta method\nBeta evidence\nBeta result\nBeta conclusion\n2",
        "Gamma heading\nGamma context\nGamma method\nGamma evidence\nGamma result\nGamma conclusion\n3",
    ]

    cleaned = clean_pages(pages)

    assert "Alpha evidence" in cleaned
    assert "Beta evidence" in cleaned
    assert "Gamma evidence" in cleaned
    tokens = cleaned.split()
    assert "1" not in tokens
    assert "2" not in tokens
    assert "3" not in tokens


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("A cost-\neffective method.", "cost-effective"),
        ("A risk-\naware controller.", "risk-aware"),
    ],
)
def test_cleaner_preserves_ambiguous_compound_hyphens(
    source: str,
    expected: str,
) -> None:
    assert expected in clean_pages([source])


def test_cleaned_paper_preserves_source_page_traceability() -> None:
    paper = ExtractedPaper(
        source_path=Path("paper.pdf"),
        source_sha256="a" * 64,
        pages=(
            ExtractedPage(page_number=1, text="First page evidence."),
            ExtractedPage(page_number=2, text="Second page evidence."),
        ),
    )

    cleaned = clean_extracted_paper(paper)

    assert cleaned.source_path == paper.source_path
    assert cleaned.source_sha256 == paper.source_sha256
    assert [page.page_number for page in cleaned.pages] == [1, 2]
    assert cleaned.pages[1].text == "Second page evidence."


def test_cleaner_does_not_remove_unique_boundary_content() -> None:
    pages = [
        "Unique first-page heading\nTechnical content.",
        "Different second-page heading\nMore technical content.",
    ]

    cleaned = clean_pages(pages)

    assert "Unique first-page heading" in cleaned
    assert "Different second-page heading" in cleaned
