from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Sequence

import fitz

from project_report.errors import PdfExtractionError
from project_report.paper.models import ExtractedPage, ExtractedPaper


Block = Sequence[object]


def _block_text(block: Block) -> str:
    if len(block) < 5:
        return ""
    return str(block[4]).strip()


def _order_blocks(blocks: list[Block], page_width: float) -> list[Block]:
    """Prefer complete left-column then right-column reading order when evident."""

    text_blocks = [block for block in blocks if _block_text(block)]
    natural = sorted(text_blocks, key=lambda block: (float(block[1]), float(block[0])))
    if len(natural) < 2 or page_width <= 0:
        return natural

    midpoint = page_width / 2
    left = [block for block in natural if float(block[2]) <= midpoint * 1.08]
    right = [block for block in natural if float(block[0]) >= midpoint * 0.92]
    if not left or not right:
        return natural

    left_edge = max(float(block[2]) for block in left)
    right_edge = min(float(block[0]) for block in right)
    if left_edge > right_edge:
        return natural

    column_ids = {id(block) for block in (*left, *right)}
    spanning = [block for block in natural if id(block) not in column_ids]
    first_column_y = min(float(block[1]) for block in (*left, *right))
    last_column_y = max(float(block[3]) for block in (*left, *right))
    before = [block for block in spanning if float(block[3]) <= first_column_y]
    after = [block for block in spanning if float(block[1]) >= last_column_y]
    middle = [
        block
        for block in spanning
        if id(block) not in {id(item) for item in (*before, *after)}
    ]
    if middle:
        return natural
    return [
        *sorted(before, key=lambda block: (float(block[1]), float(block[0]))),
        *sorted(left, key=lambda block: (float(block[1]), float(block[0]))),
        *sorted(right, key=lambda block: (float(block[1]), float(block[0]))),
        *sorted(after, key=lambda block: (float(block[1]), float(block[0]))),
    ]


def _has_reliable_text(pages: list[ExtractedPage]) -> bool:
    text = "".join(page.text for page in pages)
    return sum(character.isalnum() for character in text) >= 3


def extract_pdf(path: Path) -> ExtractedPaper:
    """Extract a page-aware text layer without silently invoking OCR."""

    source_path = Path(path)
    try:
        with fitz.open(source_path) as document:
            pages: list[ExtractedPage] = []
            for index, page in enumerate(document):
                blocks = _order_blocks(page.get_text("blocks"), float(page.rect.width))
                text = "\n".join(_block_text(block) for block in blocks if _block_text(block))
                pages.append(ExtractedPage(page_number=index + 1, text=text))
    except (fitz.FileDataError, fitz.FileNotFoundError, RuntimeError) as error:
        raise PdfExtractionError(f"Unable to extract PDF text from {source_path}: {error}") from error

    if not _has_reliable_text(pages):
        raise PdfExtractionError(
            "PDF has no reliable text layer; provide a text-based PDF or run OCR "
            "explicitly before generating the report."
        )

    source_sha256 = hashlib.sha256(source_path.read_bytes()).hexdigest()
    return ExtractedPaper(
        source_path=source_path,
        source_sha256=source_sha256,
        pages=tuple(pages),
    )
