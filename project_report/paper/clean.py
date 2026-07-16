from __future__ import annotations

from collections import Counter
import math
import re
import unicodedata
from typing import Iterable, Sequence

from project_report.paper.models import CleanedPage, CleanedPaper, ExtractedPaper


BOUNDARY_LINE_COUNT = 3
_STANDALONE_LINE_NUMBER = re.compile(r"^\s*\d{1,4}\s*$")
_LINE_BREAK_HYPHEN = re.compile(r"(?<=[A-Za-z])-\s*\n\s*(?=[a-z])")
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _visible_lines(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text.replace("\r\n", "\n").replace("\r", "\n"))
    return [line.strip() for line in normalized.split("\n") if line.strip()]


def _boundary_key(line: str) -> str:
    lowered = line.casefold()
    lowered = re.sub(r"\d+", "#", lowered)
    lowered = re.sub(r"\s+", " ", lowered)
    return lowered.strip(" -–—|•")


def _repeated_boundary_keys(page_lines: Sequence[list[str]]) -> tuple[set[str], set[str]]:
    if len(page_lines) < 2:
        return set(), set()
    required = max(2, math.ceil(len(page_lines) * 0.6))
    top_counts: Counter[str] = Counter()
    bottom_counts: Counter[str] = Counter()
    for lines in page_lines:
        top_counts.update({_boundary_key(line) for line in lines[:BOUNDARY_LINE_COUNT] if len(line) <= 200})
        bottom_counts.update({_boundary_key(line) for line in lines[-BOUNDARY_LINE_COUNT:] if len(line) <= 200})
    return (
        {key for key, count in top_counts.items() if key and count >= required},
        {key for key, count in bottom_counts.items() if key and count >= required},
    )


def _remove_page_noise(
    lines: list[str],
    repeated_top: set[str],
    repeated_bottom: set[str],
) -> list[str]:
    last_boundary_start = max(0, len(lines) - BOUNDARY_LINE_COUNT)
    kept: list[str] = []
    for index, line in enumerate(lines):
        key = _boundary_key(line)
        is_repeated_top = index < BOUNDARY_LINE_COUNT and key in repeated_top
        is_repeated_bottom = index >= last_boundary_start and key in repeated_bottom
        if is_repeated_top or is_repeated_bottom or _STANDALONE_LINE_NUMBER.fullmatch(line):
            continue
        kept.append(line)
    return kept


def _clean_page_text(lines: Iterable[str]) -> str:
    text = "\n".join(lines)
    text = text.replace("\u00ad", "")
    text = _CONTROL_CHARACTERS.sub("", text)
    text = text.replace("\ufffd", "")
    text = _LINE_BREAK_HYPHEN.sub("", text)
    paragraphs = re.split(r"\n\s*\n", text)
    reflowed = [re.sub(r"[ \t]*\n[ \t]*", " ", paragraph).strip() for paragraph in paragraphs]
    return "\n\n".join(re.sub(r"[ \t]+", " ", paragraph) for paragraph in reflowed if paragraph)


def _clean_page_sequence(pages: Sequence[str]) -> list[str]:
    page_lines = [_visible_lines(page) for page in pages]
    repeated_top, repeated_bottom = _repeated_boundary_keys(page_lines)
    return [
        _clean_page_text(_remove_page_noise(lines, repeated_top, repeated_bottom))
        for lines in page_lines
    ]


def clean_pages(pages: Sequence[str]) -> str:
    """Clean page text while retaining page separation in the returned text."""

    return "\n\n".join(text for text in _clean_page_sequence(pages) if text)


def clean_extracted_paper(paper: ExtractedPaper) -> CleanedPaper:
    """Clean an extracted paper without losing page-number traceability."""

    cleaned_text = _clean_page_sequence([page.text for page in paper.pages])
    return CleanedPaper(
        source_path=paper.source_path,
        source_sha256=paper.source_sha256,
        pages=tuple(
            CleanedPage(page_number=page.page_number, text=text)
            for page, text in zip(paper.pages, cleaned_text, strict=True)
        ),
    )
