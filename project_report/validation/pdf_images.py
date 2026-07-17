from __future__ import annotations

from collections.abc import Sequence

import fitz
from pydantic import BaseModel, ConfigDict, computed_field

from project_report.report.validate import ValidationIssue


class PageRasterEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    page_index: int
    width: int
    height: int
    dark_pixel_ratio: float
    tonal_range: int


class PdfImageValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    pages: tuple[PageRasterEvidence, ...] = ()
    issues: tuple[ValidationIssue, ...] = ()

    @computed_field
    @property
    def raster_sanity_ok(self) -> bool:
        return not self.issues


def validate_page_rasters(
    document: fitz.Document,
    *,
    blank_page_indexes: Sequence[int] = (),
) -> PdfImageValidationReport:
    """Render every page and reject empty or degenerate raster output."""

    pages: list[PageRasterEvidence] = []
    issues: list[ValidationIssue] = []
    known_blank = set(blank_page_indexes)
    for page_index, page in enumerate(document):
        pixmap = page.get_pixmap(matrix=fitz.Matrix(0.75, 0.75), colorspace=fitz.csGRAY, alpha=False)
        samples = pixmap.samples
        if not samples or pixmap.width <= 0 or pixmap.height <= 0:
            issues.append(
                ValidationIssue(
                    code="PDF_RASTER_RENDER_FAILED",
                    message=f"Page {page_index} did not produce a usable raster.",
                )
            )
            continue
        minimum = min(samples)
        maximum = max(samples)
        dark = sum(value < 245 for value in samples)
        evidence = PageRasterEvidence(
            page_index=page_index,
            width=pixmap.width,
            height=pixmap.height,
            dark_pixel_ratio=dark / len(samples),
            tonal_range=maximum - minimum,
        )
        pages.append(evidence)
        if page_index not in known_blank and (
            evidence.tonal_range < 8 or evidence.dark_pixel_ratio < 0.00005
        ):
            issues.append(
                ValidationIssue(
                    code="PDF_RASTER_NEAR_EMPTY",
                    message=f"Page {page_index} raster is unexpectedly near-empty.",
                )
            )
    return PdfImageValidationReport(pages=tuple(pages), issues=tuple(issues))


__all__ = [
    "PageRasterEvidence",
    "PdfImageValidationReport",
    "validate_page_rasters",
]
