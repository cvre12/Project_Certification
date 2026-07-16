# Automatic OCR Fallback Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a local, automatic, page-aware English Tesseract OCR fallback and prove it against the supplied 26-page image-only PDF without weakening paper-fact authority.

**Architecture:** PyMuPDF remains the first-choice native extractor. Pages with fewer than three native alphanumeric characters are rendered at 300 DPI and passed to an injected local Tesseract engine that returns TSV-derived text and confidence; Python preserves page provenance, rejects failed or unreliable OCR, and passes accepted text through the existing paper-cleaning and fact-validation boundaries.

**Tech Stack:** Python 3.11+, PyMuPDF, Pydantic 2, Tesseract OCR 5.x with `eng`, pytest, WinGet, subprocess, Typst 0.14+.

## Global Constraints

- The approved design is `docs/superpowers/specs/2026-07-17-automatic-ocr-fallback-design.md` at commit `a37c61d`.
- Finish and independently approve the currently dirty semantic/NLP prerequisite task before changing OCR product code.
- Preserve the source PDF byte-for-byte; source SHA-256 remains the source identity.
- Prefer reliable native page text and OCR only pages with fewer than three native alphanumeric characters.
- OCR fallback is automatic; do not add a user-visible OCR toggle.
- Use only local Tesseract 5.x with the exact language token `eng`; do not use cloud OCR or image-understanding model calls.
- Render OCR pages at exactly 300 DPI, use page-segmentation mode 3, request TSV, and enforce a 60-second page timeout.
- Accept OCR page text only when it contains at least three alphanumeric characters and mean non-negative word confidence is at least `55.0`.
- Preserve ordered page number, source type, OCR confidence, and source PDF SHA-256 through cleaning.
- OCR output is candidate source text only. Existing prohibitions on paper titles, authors, affiliations, organizations, dates, publication metadata, references, citations, patents, identifiers, formulas, figures, tables, and captions remain binding.
- OCR success never authorizes paper attribution to the report subject or primary organization.
- The final pipeline remains structured content -> Python -> Typst -> PDF; do not add HTML or CSS.

## Execution Prerequisite

Resume `/root/orchestration_task1` and complete the prerequisite-plan Task 1 from `docs/superpowers/plans/2026-07-17-agent-subagent-humanizer-orchestration.md`. Independently run its focused suite, full pytest, compileall, and `git diff --check`; obtain both clean task-review verdicts. The OCR task base SHA is the approved prerequisite Task 1 head, not `a37c61d`, because the design commit and the inherited dirty semantic work coexist in the same linked worktree.

---

### Task 1: Install and Wrap the Local Tesseract Runtime

**Files:**
- Modify: `project_report/errors.py`
- Create: `project_report/ocr/__init__.py`
- Create: `project_report/ocr/models.py`
- Create: `project_report/ocr/tesseract.py`
- Create: `tests/unit/test_tesseract_ocr.py`
- Create: `tests/integration/test_ocr_preflight.py`

**Interfaces:**
- Produces: `OcrPageResult`.
- Produces: protocol `OcrEngine.recognize_png(png_bytes, *, language="eng", timeout_seconds=60) -> OcrPageResult`.
- Produces: `TesseractOcrEngine(executable: Path | None = None)`.
- Produces: `OcrRuntime(executable: Path, version: str, languages: tuple[str, ...])`.
- Produces: `resolve_tesseract_executable(explicit: Path | None = None) -> Path`.
- Produces: `verify_ocr_runtime(executable: Path | None = None) -> OcrRuntime`.
- Produces stable exceptions: `OcrRuntimeError`, `OcrPageError`, and `OcrPageTimeoutError`.

- [ ] **Step 1: Verify and install the exact Windows OCR package**

Run:

```powershell
winget show --id UB-Mannheim.TesseractOCR -e
winget install --id UB-Mannheim.TesseractOCR -e --accept-package-agreements --accept-source-agreements
```

If WinGet reports that the exact ID is unavailable, query only the configured WinGet source:

```powershell
winget search Tesseract --source winget
```

Select the UB Mannheim Tesseract 5.x package, record the resolved exact ID in the task report, and do not substitute a cloud OCR product. After installation, start a fresh shell and run:

```powershell
tesseract --version
tesseract --list-langs
```

Expected: major version `5` and a line exactly equal to `eng` in the language list.

- [ ] **Step 2: Write RED model, resolver, preflight, TSV, and timeout tests**

Create tests equivalent to:

```python
def test_ocr_page_result_is_closed_and_frozen() -> None:
    result = OcrPageResult(
        text="Validated circuit boundary",
        mean_confidence=91.5,
        recognized_word_count=3,
    )
    assert result.engine == "tesseract"
    assert result.language == "eng"
    with pytest.raises(ValidationError):
        OcrPageResult.model_validate({**result.model_dump(), "extra": True})
    with pytest.raises(ValidationError):
        result.text = "changed"  # type: ignore[misc]


def test_verify_ocr_runtime_requires_tesseract_5_and_eng(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "tesseract.cmd"
    executable.write_text("@echo off\nexit /b 0\n", encoding="ascii")
    responses = iter((
        subprocess.CompletedProcess([], 0, "tesseract 5.5.0\n", ""),
        subprocess.CompletedProcess([], 0, "List of available languages (1):\neng\n", ""),
    ))
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: next(responses))
    runtime = verify_ocr_runtime(executable)
    assert runtime.version == "5.5.0"
    assert runtime.languages == ("eng",)


def test_verify_ocr_runtime_rejects_missing_eng(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "tesseract.cmd"
    executable.write_text("@echo off\nexit /b 0\n", encoding="ascii")
    responses = iter((
        subprocess.CompletedProcess([], 0, "tesseract 5.5.0\n", ""),
        subprocess.CompletedProcess([], 0, "List of available languages (1):\ndeu\n", ""),
    ))
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: next(responses))
    with pytest.raises(OcrRuntimeError, match="OCR_LANGUAGE_MISSING"):
        verify_ocr_runtime(executable)


def test_tesseract_engine_parses_text_and_mean_confidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "tesseract.cmd"
    executable.write_text("@echo off\nexit /b 0\n", encoding="ascii")
    tsv = (
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t90.0\tValidated\n"
        "5\t1\t1\t1\t1\t2\t0\t0\t10\t10\t80.0\tboundary\n"
    )
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess([], 0, tsv, ""),
    )
    result = TesseractOcrEngine(executable).recognize_png(b"png")
    assert result.text == "Validated boundary"
    assert result.mean_confidence == 85.0
    assert result.recognized_word_count == 2


def test_tesseract_engine_maps_timeout_to_stable_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "tesseract.cmd"
    executable.write_text("@echo off\nexit /b 0\n", encoding="ascii")
    def timeout(*args: object, **kwargs: object) -> object:
        raise subprocess.TimeoutExpired("tesseract", 60)
    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(OcrPageTimeoutError, match="OCR_PAGE_TIMEOUT"):
        TesseractOcrEngine(executable).recognize_png(b"png")
```

- [ ] **Step 3: Run the RED suite**

Run:

```powershell
python -m pytest tests/unit/test_tesseract_ocr.py tests/integration/test_ocr_preflight.py -v
```

Expected: collection/import failures because the OCR package and interfaces do not exist.

- [ ] **Step 4: Implement the closed models and injected engine**

Implement `OcrPageResult`, `OcrRuntime`, and `OcrEngine` exactly as declared by the approved design. The production command must be equivalent to:

```python
command = [
    str(self.executable),
    "stdin",
    "stdout",
    "-l",
    language,
    "--psm",
    "3",
    "tsv",
]
completed = subprocess.run(
    command,
    input=png_bytes,
    capture_output=True,
    check=False,
    timeout=timeout_seconds,
)
```

Decode TSV as UTF-8 with replacement disabled. Require the canonical TSV columns, retain rows whose `text` is nonempty and whose confidence parses to a value at least zero, reconstruct lines by `(page_num, block_num, par_num, line_num)`, and calculate the arithmetic mean of retained confidence values. A successful empty TSV returns empty text, `None` confidence, and zero words. A nonzero exit, undecodable/malformed TSV, or unexpected schema raises `OcrPageError` containing `OCR_PAGE_FAILED` but no OCR text.

Executable resolution order is: explicit path, `TESSERACT_EXE`, `shutil.which("tesseract")`, then the existing standard paths `C:\Program Files\Tesseract-OCR\tesseract.exe` and `C:\Program Files (x86)\Tesseract-OCR\tesseract.exe`. Do not search arbitrary directories.

- [ ] **Step 5: Run GREEN and the real runtime smoke**

Run:

```powershell
python -m pytest tests/unit/test_tesseract_ocr.py tests/integration/test_ocr_preflight.py -q
python -c "from project_report.ocr import verify_ocr_runtime; print(verify_ocr_runtime())"
```

Expected: tests pass; the smoke prints Tesseract 5.x and `eng`.

- [ ] **Step 6: Commit**

```powershell
git add project_report/errors.py project_report/ocr tests/unit/test_tesseract_ocr.py tests/integration/test_ocr_preflight.py
git commit -m "feat: add local tesseract OCR runtime"
```

---

### Task 2: Add Page-Aware Automatic OCR Extraction

**Files:**
- Modify: `project_report/paper/models.py`
- Modify: `project_report/paper/extract.py`
- Modify: `project_report/paper/clean.py`
- Modify: `project_report/paper/__init__.py`
- Modify: `tests/integration/test_paper_facts.py`
- Modify: `tests/unit/test_paper_cleaning.py`
- Create: `tests/integration/test_automatic_ocr_extraction.py`

**Interfaces:**
- Extends: `ExtractedPage.text_source: Literal["native", "ocr", "empty"] = "native"`.
- Extends: `ExtractedPage.ocr_confidence: float | None = None`.
- Extends the same provenance fields on `CleanedPage`.
- Extends: `extract_pdf(path, *, ocr_engine=None, render_dpi=300, ocr_timeout_seconds=60) -> ExtractedPaper`.
- Consumes: `OcrEngine` and `TesseractOcrEngine` from Task 1.

- [ ] **Step 1: Write RED automatic fallback and provenance tests**

Use a deterministic fake:

```python
class RecordingOcrEngine:
    def __init__(self, results: tuple[OcrPageResult, ...]) -> None:
        self.results = iter(results)
        self.calls: list[tuple[bytes, str, int]] = []

    def recognize_png(
        self,
        png_bytes: bytes,
        *,
        language: Literal["eng"] = "eng",
        timeout_seconds: int = 60,
    ) -> OcrPageResult:
        self.calls.append((png_bytes, language, timeout_seconds))
        return next(self.results)
```

Cover at minimum:

```python
def test_native_text_page_never_calls_ocr(tmp_path: Path) -> None:
    pdf = make_native_pdf(tmp_path, "Native validation method")
    engine = RecordingOcrEngine(())
    paper = extract_pdf(pdf, ocr_engine=engine)
    assert engine.calls == []
    assert paper.pages[0].text_source == "native"
    assert paper.pages[0].ocr_confidence is None


def test_image_only_page_automatically_uses_ocr(tmp_path: Path) -> None:
    pdf = make_image_only_pdf(tmp_path)
    engine = RecordingOcrEngine((OcrPageResult(
        text="Recovered technical method",
        mean_confidence=92.0,
        recognized_word_count=3,
    ),))
    paper = extract_pdf(pdf, ocr_engine=engine)
    assert len(engine.calls) == 1
    assert engine.calls[0][1:] == ("eng", 60)
    assert paper.pages[0].text == "Recovered technical method"
    assert paper.pages[0].text_source == "ocr"
    assert paper.pages[0].ocr_confidence == 92.0


def test_mixed_pdf_preserves_native_ocr_and_empty_page_order(tmp_path: Path) -> None:
    pdf = make_mixed_pdf(tmp_path)
    engine = RecordingOcrEngine((
        OcrPageResult(text="Recovered scan", mean_confidence=88.0, recognized_word_count=2),
        OcrPageResult(text="", mean_confidence=None, recognized_word_count=0),
    ))
    paper = extract_pdf(pdf, ocr_engine=engine)
    assert [page.page_number for page in paper.pages] == [1, 2, 3]
    assert [page.text_source for page in paper.pages] == ["native", "ocr", "empty"]


def test_low_confidence_only_document_fails_closed(tmp_path: Path) -> None:
    pdf = make_image_only_pdf(tmp_path)
    engine = RecordingOcrEngine((OcrPageResult(
        text="Unreliable recovered text",
        mean_confidence=54.99,
        recognized_word_count=3,
    ),))
    with pytest.raises(PdfExtractionError, match="OCR_OUTPUT_UNRELIABLE"):
        extract_pdf(pdf, ocr_engine=engine)


def test_cleaning_preserves_ocr_provenance(tmp_path: Path) -> None:
    paper = ExtractedPaper(
        source_path=tmp_path / "scan.pdf",
        source_sha256="a" * 64,
        pages=(ExtractedPage(
            page_number=1,
            text="Recovered technical method",
            text_source="ocr",
            ocr_confidence=90.0,
        ),),
    )
    cleaned = clean_extracted_paper(paper)
    assert cleaned.pages[0].text_source == "ocr"
    assert cleaned.pages[0].ocr_confidence == 90.0
```

The mixed fixture must give the OCR page at least three alphanumeric characters in accepted text; `recognized_word_count` is audit metadata and does not replace the alphanumeric check.

- [ ] **Step 2: Run RED**

Run:

```powershell
python -m pytest tests/integration/test_automatic_ocr_extraction.py tests/integration/test_paper_facts.py tests/unit/test_paper_cleaning.py -v
```

Expected: failures because page provenance and OCR fallback do not exist; retain the existing image-only rejection test until its expectation is replaced by automatic fallback coverage.

- [ ] **Step 3: Implement provenance validation**

Add a model validator to both page models:

```python
@model_validator(mode="after")
def validate_text_provenance(self) -> Self:
    if self.text_source == "ocr" and self.ocr_confidence is None:
        raise ValueError("OCR pages require ocr_confidence")
    if self.text_source != "ocr" and self.ocr_confidence is not None:
        raise ValueError("only OCR pages may contain ocr_confidence")
    return self
```

Use `Field(default=None, ge=0.0, le=100.0)` for confidence. Propagate the two fields unchanged in `clean_extracted_paper`.

- [ ] **Step 4: Implement lazy per-page OCR fallback**

Preserve the existing native block ordering. Use this reliability predicate for native and OCR text:

```python
def _has_reliable_text(text: str) -> bool:
    return sum(character.isalnum() for character in text) >= 3
```

Construct `TesseractOcrEngine()` lazily only when the first unreliable page is encountered and no injected engine was supplied. Render with:

```python
scale = render_dpi / 72
png_bytes = page.get_pixmap(
    matrix=fitz.Matrix(scale, scale),
    alpha=False,
).tobytes("png")
```

Accept OCR only when `_has_reliable_text(result.text)` and `result.mean_confidence is not None and result.mean_confidence >= 55.0`. Otherwise retain an empty page with source `empty`. After all pages, raise `PdfExtractionError("OCR_OUTPUT_UNRELIABLE: ...")` if no page has reliable accepted text. Map OCR page exceptions to a `PdfExtractionError` that includes the stable OCR code and page number but not page text.

- [ ] **Step 5: Run GREEN, full paper tests, and compile checks**

Run:

```powershell
python -m pytest tests/integration/test_automatic_ocr_extraction.py tests/integration/test_paper_facts.py tests/unit/test_paper_cleaning.py -q
python -m pytest -q
python -m compileall -q project_report tests
git diff --check
```

- [ ] **Step 6: Commit**

```powershell
git add project_report/paper project_report/ocr tests/integration/test_automatic_ocr_extraction.py tests/integration/test_paper_facts.py tests/unit/test_paper_cleaning.py
git commit -m "feat: automatically OCR image-only PDF pages"
```

---

### Task 3: Integrate OCR Preflight and Re-test the Supplied Scan

**Files:**
- Modify: `project_report/workflow/preflight.py`
- Modify: `tests/unit/test_preflight.py`
- Create: `scripts/smoke_ocr_pdf.py`
- Create: `tests/integration/test_ocr_smoke_script.py`
- Write ignored report: `.superpowers/sdd/ocr-real-input-smoke.md`

**Interfaces:**
- Extends workflow preflight with `OCR_RUNTIME_MISSING`, `OCR_VERSION_UNSUPPORTED`, and `OCR_LANGUAGE_MISSING` issues.
- Produces CLI: `python scripts/smoke_ocr_pdf.py --pdf <path>`.
- Smoke JSON keys: `source_sha256`, `page_count`, `native_pages`, `ocr_pages`, `empty_pages`, `mean_ocr_confidence`, `cleaned_characters`, `first_nonempty_page`, `extraction_error`.

- [ ] **Step 1: Write RED preflight and smoke-script tests**

Add focused tests that monkeypatch `verify_ocr_runtime` to raise each stable runtime error and assert the corresponding `EnvironmentIssue`. The install command must contain:

```text
winget install --id UB-Mannheim.TesseractOCR -e
```

The smoke-script integration test creates a one-page native PDF, invokes the script with `subprocess.run`, parses stdout as one JSON object, and asserts no paper text appears in stderr.

- [ ] **Step 2: Run RED**

```powershell
python -m pytest tests/unit/test_preflight.py tests/integration/test_ocr_smoke_script.py -v
```

Expected: missing OCR preflight issues and missing script.

- [ ] **Step 3: Implement preflight and the read-only smoke CLI**

The smoke script accepts one required `--pdf` path, calls `extract_pdf`, calls `clean_extracted_paper`, emits only the declared JSON keys, and exits nonzero with `extraction_error` populated on a stable extraction failure. It never emits extracted page text, metadata, names, organizations, dates, or patent identifiers.

- [ ] **Step 4: Run focused and repository verification**

```powershell
python -m pytest tests/unit/test_preflight.py tests/integration/test_ocr_smoke_script.py tests/integration/test_automatic_ocr_extraction.py tests/integration/test_ocr_preflight.py -q
python -m pytest -q
python -m compileall -q project_report tests scripts
python -m pip check
git diff --check
```

- [ ] **Step 5: Run the real 26-page PDF smoke**

```powershell
python scripts/smoke_ocr_pdf.py --pdf 'E:\projects\work\4.8\Jia Zhou\工作证明半成品\#Jia Zhou周佳--无锡中普微电子有限公司（滨湖）\Jia Zhou周佳 论文+专利\Jia Zhou专利\1.2020 Method of fabricating an electrical circuit assembly on a flexible substrate.pdf'
```

Expected: `page_count` is `26`, `ocr_pages` is greater than zero, `cleaned_characters` is greater than zero, and no OCR/runtime error is present. Record the exact JSON, Tesseract version, command, elapsed time, and any empty or low-confidence pages in `.superpowers/sdd/ocr-real-input-smoke.md`.

Do not claim the source matches the supplied machine-learning work description. That semantic verdict belongs to the later candidate-fact and frozen-authority stages. Report only whether reliable page-aware text was recovered.

- [ ] **Step 6: Commit**

```powershell
git add project_report/workflow/preflight.py tests/unit/test_preflight.py scripts/smoke_ocr_pdf.py tests/integration/test_ocr_smoke_script.py
git commit -m "feat: preflight and smoke test automatic OCR"
```

- [ ] **Step 7: Review gate**

Generate a review package from the approved OCR task base SHA to `HEAD`. Dispatch a fresh reviewer with the design, this task plan, implementer reports, and review package. Fix every Critical and Important finding, record Minor findings in `.superpowers/sdd/progress.md`, rerun the focused and full verification commands, and obtain both:

```text
Spec Compliance: ✅
Task quality: Approved
```

Only after this gate may OCR-derived cleaned text enter the planned paper-chunk distillation task.
