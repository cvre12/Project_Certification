from pathlib import Path

import pytest
from pydantic import ValidationError

from project_report.paper.chunks import chunk_cleaned_paper
from project_report.paper.models import CleanedPage, CleanedPaper


def sample_cleaned_paper() -> CleanedPaper:
    return CleanedPaper(
        source_path=Path("paper.pdf"),
        source_sha256="a" * 64,
        pages=(
            CleanedPage(page_number=1, text="Finite Element Analysis validates the controller boundary."),
            CleanedPage(page_number=2, text="Eastlake Research Institute authored the source paper."),
        ),
    )


def test_chunks_preserve_page_provenance_and_bounded_overlap() -> None:
    chunks = chunk_cleaned_paper(sample_cleaned_paper(), max_words=12, overlap_words=2)
    assert len(chunks) >= 2
    assert tuple(chunk.chunk_index for chunk in chunks) == tuple(range(len(chunks)))
    assert all(chunk.source_sha256 == "a" * 64 for chunk in chunks)
    assert all(chunk.source_pages for chunk in chunks)
    assert chunks[0].source_pages == (1, 2)
    assert chunks[1].source_pages == (2,)
    assert chunks[1].text == "authored the source paper."


@pytest.mark.parametrize(
    ("max_words", "overlap_words", "message"),
    [
        (0, 0, "max_words"),
        (12, -1, "overlap_words"),
        (12, 12, "overlap_words"),
        (12, 13, "overlap_words"),
    ],
)
def test_chunking_rejects_invalid_window_configuration(
    max_words: int, overlap_words: int, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        chunk_cleaned_paper(
            sample_cleaned_paper(),
            max_words=max_words,
            overlap_words=overlap_words,
        )


def test_chunk_ids_bind_source_config_pages_index_and_exact_text() -> None:
    paper = sample_cleaned_paper()
    first = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    repeated = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    changed_text = chunk_cleaned_paper(
        paper.model_copy(
            update={
                "pages": (
                    paper.pages[0].model_copy(
                        update={"text": paper.pages[0].text + " changed"}
                    ),
                    paper.pages[1],
                )
            }
        ),
        max_words=12,
        overlap_words=2,
    )
    changed_config = chunk_cleaned_paper(paper, max_words=11, overlap_words=2)

    assert tuple(chunk.chunk_id for chunk in first) == tuple(
        chunk.chunk_id for chunk in repeated
    )
    assert first[0].chunk_id != changed_text[0].chunk_id
    assert first[0].chunk_id != changed_config[0].chunk_id
    assert f":12:2:{len(first)}:0:1,2:" in first[0].chunk_id


def test_chunk_model_is_closed_and_frozen() -> None:
    chunk = chunk_cleaned_paper(
        sample_cleaned_paper(), max_words=12, overlap_words=2
    )[0]
    payload = chunk.model_dump()
    payload["unexpected"] = True

    with pytest.raises(ValidationError, match="Extra inputs"):
        type(chunk).model_validate(payload)
    with pytest.raises(ValidationError, match="frozen"):
        chunk.text = "changed"  # type: ignore[misc]
