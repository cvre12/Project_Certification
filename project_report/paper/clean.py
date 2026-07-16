from __future__ import annotations

from collections import Counter
import math
import re
import unicodedata
from typing import Iterable, Sequence

from project_report.paper.models import CleanedPage, CleanedPaper, ExtractedPaper


BOUNDARY_LINE_COUNT = 3
_PURE_NUMERIC = re.compile(r"^\s*\d+\s*$")
_STANDALONE_LINE_NUMBER = re.compile(r"^\s*\d{1,4}\s*$")
_FORMATTED_PAGINATION = re.compile(
    r"^page\s+(?P<page>\d+)\s+of\s+(?P<total>\d+)$",
    re.IGNORECASE,
)
_LINE_BREAK_HYPHEN = re.compile(
    r"(?P<prefix>[A-Za-z]{2,})-\s*\n\s*(?P<continuation>[a-z][A-Za-z]*)"
)
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SUPPORTED_DEHYPHENATION_FRAGMENTS = frozenset(
    {
        "able",
        "ance",
        "ence",
        "ible",
        "ical",
        "ically",
        "isation",
        "ity",
        "ization",
        "ment",
        "ness",
        "sion",
        "tion",
    }
)


def _visible_lines(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text.replace("\r\n", "\n").replace("\r", "\n"))
    return [line.strip() for line in normalized.split("\n") if line.strip()]


def _boundary_key(line: str) -> str:
    if _PURE_NUMERIC.fullmatch(line):
        # Dedicated sequence rules exclusively decide whether pure numerics are noise.
        return ""
    normalized = re.sub(r"\s+", " ", line.casefold()).strip(" -–—|•")
    pagination = _FORMATTED_PAGINATION.fullmatch(normalized)
    if pagination:
        return f"page # of {pagination.group('total')}"
    return normalized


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
    page_index: int,
    lines: list[str],
    repeated_top: set[str],
    repeated_bottom: set[str],
    line_number_positions: set[tuple[int, int]],
) -> list[str]:
    last_boundary_start = max(0, len(lines) - BOUNDARY_LINE_COUNT)
    kept: list[str] = []
    for index, line in enumerate(lines):
        key = _boundary_key(line)
        is_repeated_top = index < BOUNDARY_LINE_COUNT and key in repeated_top
        is_repeated_bottom = index >= last_boundary_start and key in repeated_bottom
        if (
            is_repeated_top
            or is_repeated_bottom
            or (page_index, index) in line_number_positions
        ):
            continue
        kept.append(line)
    return kept


def _relative_line_position(index: int, line_count: int) -> float:
    return index / max(1, line_count - 1)


def _numeric_candidates(lines: list[str]) -> list[tuple[int, int]]:
    """Return numeric body lines, leaving boundary pagination to its own rule."""

    body_start = BOUNDARY_LINE_COUNT
    body_end = max(body_start, len(lines) - BOUNDARY_LINE_COUNT)
    return [
        (index, int(line))
        for index, line in enumerate(lines[body_start:body_end], start=body_start)
        if _STANDALONE_LINE_NUMBER.fullmatch(line)
    ]


def _sequential_line_number_positions(
    page_lines: Sequence[list[str]],
) -> set[tuple[int, int]]:
    """Require one +1 value per page within one line and 0.12 relative drift."""

    if len(page_lines) < 2 or any(not lines for lines in page_lines):
        return set()
    candidates = [_numeric_candidates(lines) for lines in page_lines]
    if any(not page_candidates for page_candidates in candidates):
        return set()

    removable: set[tuple[int, int]] = set()
    for anchor_index, anchor_value in candidates[0]:
        anchor_relative = _relative_line_position(anchor_index, len(page_lines[0]))
        sequence = [(0, anchor_index)]
        for page_index, page_candidates in enumerate(candidates[1:], start=1):
            expected_value = anchor_value + page_index
            matches = [
                index
                for index, value in page_candidates
                if value == expected_value
                and abs(index - anchor_index) <= 1
                and abs(
                    _relative_line_position(index, len(page_lines[page_index]))
                    - anchor_relative
                )
                <= 0.12
            ]
            if len(matches) != 1:
                sequence = []
                break
            sequence.append((page_index, matches[0]))
        if len(sequence) == len(page_lines):
            removable.update(sequence)
    return removable


def _boundary_number_candidates(
    lines: list[str],
) -> list[tuple[int, int, tuple[str, int]]]:
    """Return numeric boundary lines keyed by their top or bottom offset."""

    candidates: list[tuple[int, int, tuple[str, int]]] = []
    last_boundary_start = max(0, len(lines) - BOUNDARY_LINE_COUNT)
    for index, line in enumerate(lines):
        if not _STANDALONE_LINE_NUMBER.fullmatch(line):
            continue
        value = int(line)
        if index < BOUNDARY_LINE_COUNT:
            candidates.append((index, value, ("top", index)))
        if index >= last_boundary_start:
            candidates.append((index, value, ("bottom", len(lines) - 1 - index)))
    return candidates


def _sequential_boundary_page_number_positions(
    page_lines: Sequence[list[str]],
) -> set[tuple[int, int]]:
    """Remove only +1 pagination repeated at one top or bottom boundary slot."""

    if len(page_lines) < 2 or any(not lines for lines in page_lines):
        return set()
    candidates = [_boundary_number_candidates(lines) for lines in page_lines]
    if any(not page_candidates for page_candidates in candidates):
        return set()

    removable: set[tuple[int, int]] = set()
    for anchor_index, anchor_value, anchor_slot in candidates[0]:
        sequence = [(0, anchor_index)]
        for page_index, page_candidates in enumerate(candidates[1:], start=1):
            expected_value = anchor_value + page_index
            matches = [
                index
                for index, value, slot in page_candidates
                if value == expected_value and slot == anchor_slot
            ]
            if len(matches) != 1:
                sequence = []
                break
            sequence.append((page_index, matches[0]))
        if len(sequence) == len(page_lines):
            removable.update(sequence)
    return removable


def _join_line_break_hyphen(match: re.Match[str]) -> str:
    continuation = match.group("continuation")
    separator = (
        ""
        if continuation.casefold() in _SUPPORTED_DEHYPHENATION_FRAGMENTS
        else "-"
    )
    return f"{match.group('prefix')}{separator}{continuation}"


def _clean_page_text(lines: Iterable[str]) -> str:
    text = "\n".join(lines)
    text = text.replace("\u00ad", "")
    text = _CONTROL_CHARACTERS.sub("", text)
    text = text.replace("\ufffd", "")
    text = _LINE_BREAK_HYPHEN.sub(_join_line_break_hyphen, text)
    paragraphs = re.split(r"\n\s*\n", text)
    reflowed = [re.sub(r"[ \t]*\n[ \t]*", " ", paragraph).strip() for paragraph in paragraphs]
    return "\n\n".join(re.sub(r"[ \t]+", " ", paragraph) for paragraph in reflowed if paragraph)


def _clean_page_sequence(pages: Sequence[str]) -> list[str]:
    page_lines = [_visible_lines(page) for page in pages]
    repeated_top, repeated_bottom = _repeated_boundary_keys(page_lines)
    line_number_positions = _sequential_line_number_positions(page_lines)
    line_number_positions.update(
        _sequential_boundary_page_number_positions(page_lines)
    )
    return [
        _clean_page_text(
            _remove_page_noise(
                page_index,
                lines,
                repeated_top,
                repeated_bottom,
                line_number_positions,
            )
        )
        for page_index, lines in enumerate(page_lines)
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
