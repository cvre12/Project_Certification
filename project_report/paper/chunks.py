from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import re

from project_report.paper.models import CleanedPaper, PaperChunk


@dataclass(frozen=True)
class _ChunkIdentity:
    source_sha256: str
    max_words: int
    overlap_words: int
    expected_count: int
    chunk_index: int
    source_pages: tuple[int, ...]
    digest: str


def _build_chunk_id(
    *,
    source_sha256: str,
    max_words: int,
    overlap_words: int,
    expected_count: int,
    chunk_index: int,
    source_pages: tuple[int, ...],
    text: str,
) -> str:
    payload = json.dumps(
        {
            "chunk_index": chunk_index,
            "expected_count": expected_count,
            "max_words": max_words,
            "overlap_words": overlap_words,
            "source_pages": source_pages,
            "source_sha256": source_sha256,
            "text": text,
        },
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    digest = sha256(payload).hexdigest()
    pages = ",".join(str(page) for page in source_pages)
    return (
        f"chunk:v1:{source_sha256}:{max_words}:{overlap_words}:"
        f"{expected_count}:{chunk_index}:{pages}:{digest}"
    )


def _parse_chunk_id(chunk_id: str) -> _ChunkIdentity:
    parts = chunk_id.split(":")
    if len(parts) != 9 or parts[:2] != ["chunk", "v1"]:
        raise ValueError("invalid chunk_id")
    _, _, source_sha256, max_text, overlap_text, count_text, index_text, pages_text, digest = parts
    try:
        max_words = int(max_text)
        overlap_words = int(overlap_text)
        expected_count = int(count_text)
        chunk_index = int(index_text)
        source_pages = tuple(int(page) for page in pages_text.split(","))
    except ValueError as error:
        raise ValueError("invalid chunk_id") from error
    if (
        not re.fullmatch(r"[0-9a-f]{64}", source_sha256)
        or max_words <= 0
        or overlap_words < 0
        or overlap_words >= max_words
        or expected_count <= 0
        or chunk_index < 0
        or not source_pages
        or any(page <= 0 for page in source_pages)
        or tuple(sorted(set(source_pages))) != source_pages
        or not re.fullmatch(r"[0-9a-f]{64}", digest)
    ):
        raise ValueError("invalid chunk_id")
    return _ChunkIdentity(
        source_sha256=source_sha256,
        max_words=max_words,
        overlap_words=overlap_words,
        expected_count=expected_count,
        chunk_index=chunk_index,
        source_pages=source_pages,
        digest=digest,
    )


def chunk_cleaned_paper(
    paper: CleanedPaper,
    max_words: int = 6000,
    overlap_words: int = 200,
) -> tuple[PaperChunk, ...]:
    """Split Python-cleaned page text into deterministic overlapping windows."""

    if max_words <= 0:
        raise ValueError("max_words must be greater than zero")
    if overlap_words < 0:
        raise ValueError("overlap_words must not be negative")
    if overlap_words >= max_words:
        raise ValueError("overlap_words must be smaller than max_words")
    if paper.source_sha256 is None:
        raise ValueError("cleaned paper requires source_sha256 before chunking")

    page_words = tuple(
        (word, page.page_number)
        for page in paper.pages
        for word in page.text.split()
    )
    if not page_words:
        return ()

    step = max_words - overlap_words
    windows: list[tuple[str, tuple[int, ...]]] = []
    for start in range(0, len(page_words), step):
        window = page_words[start : start + max_words]
        if not window:
            break
        text = " ".join(word for word, _ in window)
        source_pages = tuple(dict.fromkeys(page_number for _, page_number in window))
        windows.append((text, source_pages))
        if start + max_words >= len(page_words):
            break

    expected_count = len(windows)
    chunks: list[PaperChunk] = []
    for chunk_index, (text, source_pages) in enumerate(windows):
        chunks.append(
            PaperChunk(
                chunk_id=_build_chunk_id(
                    source_sha256=paper.source_sha256,
                    max_words=max_words,
                    overlap_words=overlap_words,
                    expected_count=expected_count,
                    chunk_index=chunk_index,
                    source_pages=source_pages,
                    text=text,
                ),
                chunk_index=chunk_index,
                source_sha256=paper.source_sha256,
                source_pages=source_pages,
                text=text,
            )
        )
    return tuple(chunks)
