# Automatic OCR Fallback Design

## Purpose

Add a local, automatic OCR fallback to the Python paper-ingestion boundary so
that image-only and mixed-content PDFs can be processed without weakening the
project's fact, identity, language, organization, or provenance controls.

The OCR layer extracts candidate source text only. It does not establish
authorship, employment, ownership, project participation, or report truth.
Python continues to validate, merge, freeze, and publish facts, and Typst
continues to own final document rendering.

## Scope

This change covers English OCR for the currently frozen output language
`English`. It installs and preflights a local Tesseract runtime, adds a
page-aware OCR abstraction, automatically invokes OCR only where the native PDF
text layer is unreliable, and records enough provenance to audit which pages
used OCR.

The change does not add cloud OCR, image-understanding model calls, handwritten
text recognition, multilingual OCR selection, PDF rewriting, searchable-PDF
generation, or visual figure/table interpretation.

## Binding Constraints

- The source PDF is read-only and its SHA-256 digest remains the source identity.
- Native text is preferred whenever a page has a reliable text layer.
- OCR is automatic for pages without reliable native text; no user toggle is
  required.
- OCR uses only a local Tesseract executable and the English language pack
  `eng`.
- No paper content is uploaded to an external OCR or model service.
- OCR output remains a candidate artifact and must pass the existing cleaning,
  chunking, fact-validation, organization, date, source-metadata, quantity, and
  language gates.
- Paper titles, authors, affiliations, organizations, dates, publication data,
  references, citations, patents, identifiers, formulas, figures, tables, and
  captions remain prohibited report material even when recovered by OCR.
- A successful OCR call never authorizes attribution of the paper or patent to
  the report subject.
- OCR failure is closed: missing runtime, missing language data, timeout,
  malformed TSV output, or a document with no reliable extracted text prevents
  fact publication.
- The final pipeline remains structured content -> Python -> Typst -> PDF. OCR
  does not introduce HTML or CSS.

## Runtime Choice

Use Tesseract OCR 5.x installed locally on Windows. The preferred installation
source is the maintained UB Mannheim Windows package, discoverable through the
exact WinGet package identifier `UB-Mannheim.TesseractOCR` when available.

Python invokes the Tesseract CLI through a bounded subprocess. PyMuPDF renders
only pages that require OCR to PNG bytes. Tesseract reads the image from
standard input and returns TSV through standard output. This avoids cloud
dependencies, avoids modifying the source PDF, and avoids persistent temporary
page images.

The runtime preflight verifies all of the following:

1. the configured or discovered executable exists;
2. `tesseract --version` reports major version 5;
3. `tesseract --list-langs` contains exactly the required language token `eng`;
4. one bounded smoke recognition succeeds before a workflow run is allowed to
   publish OCR-derived artifacts.

## Components and Interfaces

### OCR models

Create frozen, closed models in a focused OCR module:

```python
class OcrPageResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str
    mean_confidence: float | None = Field(default=None, ge=0.0, le=100.0)
    recognized_word_count: int = Field(ge=0)
    engine: Literal["tesseract"] = "tesseract"
    language: Literal["eng"] = "eng"
```

Expose an injected engine boundary:

```python
class OcrEngine(Protocol):
    def recognize_png(
        self,
        png_bytes: bytes,
        *,
        language: Literal["eng"] = "eng",
        timeout_seconds: int = 60,
    ) -> OcrPageResult: ...
```

Production uses `TesseractOcrEngine`; tests use a deterministic fake.

### Page provenance

Extend each extracted page with backward-compatible defaults:

```python
text_source: Literal["native", "ocr", "empty"] = "native"
ocr_confidence: float | None = None
```

The rules are:

- `native`: reliable text came from the PDF text layer;
- `ocr`: the native page text was unreliable and accepted OCR text replaced it;
- `empty`: neither native extraction nor OCR produced usable narrative text;
- `ocr_confidence` is present only when `text_source == "ocr"`.

The page number and source PDF SHA-256 remain unchanged. Downstream cleaned
pages retain the same source ordering and page-number traceability.

### Extraction entry point

The public extraction entry point keeps its current default behavior for
callers while accepting an injected engine for tests and explicit runtime
construction:

```python
def extract_pdf(
    path: Path,
    *,
    ocr_engine: OcrEngine | None = None,
    render_dpi: int = 300,
    ocr_timeout_seconds: int = 60,
) -> ExtractedPaper: ...
```

When `ocr_engine` is `None`, production constructs the preflighted local
Tesseract engine automatically. A missing runtime raises a stable OCR-specific
error only if at least one page actually needs OCR; text-based PDFs do not
require Tesseract merely to extract native text.

## Automatic Fallback Algorithm

For every page, in original order:

1. Extract and order native text blocks using the existing PyMuPDF logic.
2. Treat the page as native when its extracted text contains at least three
   alphanumeric characters.
3. Otherwise render that page at exactly 300 DPI to PNG bytes.
4. Invoke Tesseract with `eng`, page-segmentation mode 3, TSV output, and a
   60-second per-page timeout.
5. Parse non-negative TSV confidence values and reconstruct text in Tesseract's
   line order.
6. Accept OCR text when it contains at least three alphanumeric characters and
   its mean confidence is at least 55.0.
7. Mark a page `empty` when OCR returns no usable text. This is permitted for
   genuinely blank or illustration-only pages, but such pages contribute no
   facts.
8. Reject the document when no page contains reliable native or accepted OCR
   text.
9. Reject the document when Tesseract reports an execution failure, timeout,
   unavailable English language data, or malformed TSV for a page that requires
   OCR.

Mixed PDFs therefore preserve reliable native pages and OCR only the image-only
pages. Completion order cannot alter page order.

## Error Model

Introduce stable errors or issue codes with actionable messages:

- `OCR_RUNTIME_MISSING`: Tesseract cannot be located when OCR is required.
- `OCR_VERSION_UNSUPPORTED`: the executable is not Tesseract 5.x.
- `OCR_LANGUAGE_MISSING`: the `eng` trained-data language is unavailable.
- `OCR_PAGE_TIMEOUT`: recognition exceeded the fixed page timeout.
- `OCR_PAGE_FAILED`: Tesseract returned a nonzero exit or malformed TSV.
- `OCR_OUTPUT_UNRELIABLE`: the completed document contains no reliable native
  or OCR text.

Messages may name the affected page number and remediation command. They must
not include extracted paper text, personal information, or report content.

## Artifacts and Auditability

The frozen paper artifacts will record:

- source PDF SHA-256;
- ordered page numbers;
- each page's `text_source`;
- accepted per-page OCR confidence when available;
- OCR engine name, version, and language;
- counts of native, OCR, and empty pages.

Raw page images are transient and are not retained. OCR text follows the same
artifact permissions and redaction rules as native extracted text. Model-facing
paper chunks contain cleaned text and source-page provenance, not OCR runtime
paths or commands.

## Relationship to the Current Sample

The supplied 26-page patent PDF has zero native text characters and one raster
image per page, so every page is eligible for automatic OCR. A successful OCR
run permits only subsequent technical-fact evaluation. The filename and PDF
metadata indicate flexible-substrate electrical-circuit patent material; that
evidence does not match the supplied machine-learning, convex-optimization, and
legged-robotics work description by itself. Patent identifiers, title,
inventors, assignees, dates, and ownership remain prohibited and cannot be
attributed to Jeremy Zico Kolter or Massachusetts Institute of Technology.

## Testing Strategy

Implementation follows RED -> GREEN TDD and includes:

1. a native-text PDF test proving OCR is not constructed or called;
2. an image-only PDF test proving automatic OCR is called page by page;
3. a mixed-PDF test proving native and OCR pages preserve their source order;
4. provenance tests for `text_source`, page number, confidence, and source hash;
5. missing-runtime and missing-`eng` preflight tests;
6. timeout, nonzero-exit, malformed-TSV, and low-confidence tests;
7. a blank-page test proving an empty page is allowed only when the document
   contains other reliable pages;
8. a document-level failure test when no reliable text exists;
9. a deterministic fake-engine unit suite that does not require Tesseract;
10. a local Tesseract integration smoke test using a generated English scan;
11. a real-input smoke run against the supplied 26-page PDF after installation,
    reporting extraction counts, OCR confidence, prohibited metadata detection,
    and whether any source-supported technical facts survive validation.

The full repository suite, `compileall`, dependency checks, and `git diff
--check` remain required before completion.

## Delivery Order

The existing dirty Task 1 semantic/NLP work is preserved and completed first so
that its `pyproject.toml`, configuration, and validation changes are not mixed
with OCR work. OCR is then implemented as a separate reviewed task and commit.
After OCR verification, the supplied PDF is tested again. A final report is
generated only if OCR-derived facts pass all downstream authority gates and the
remaining report/Typst tasks are complete.
