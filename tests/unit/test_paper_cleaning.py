from pathlib import Path

from project_report.paper.clean import clean_extracted_paper, clean_pages
from project_report.paper.models import ExtractedPage, ExtractedPaper


def test_cleaner_removes_repeated_headers_and_dehyphenates() -> None:
    pages = [
        "JOURNAL HEADER\nA robust optimiza-\ntion method.",
        "JOURNAL HEADER\nThe method improves stability.",
    ]

    cleaned = clean_pages(pages)

    assert "JOURNAL HEADER" not in cleaned
    assert "optimization" in cleaned


def test_cleaner_removes_repeated_footers_line_numbers_and_soft_hyphens() -> None:
    pages = [
        "Study context\n12\ninter\u00adoperable systems\nPage 1 of 2",
        "Validation results\n13\nremain traceable\nPage 2 of 2",
    ]

    cleaned = clean_pages(pages)

    assert "Page 1 of 2" not in cleaned
    assert "Page 2 of 2" not in cleaned
    assert "\n12\n" not in f"\n{cleaned}\n"
    assert "\n13\n" not in f"\n{cleaned}\n"
    assert "interoperable systems" in cleaned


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
