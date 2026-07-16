# Agent, Subagent, and Humanizer Orchestration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Finish Task 8 with a frozen single-language, impersonal, Humanizer-assisted content pipeline; distill papers through bounded subagent calls; and replace heuristic organization detection with source-derived authority plus a pinned offline POS/NER gate before resuming the original plan at Task 9.

**Architecture:** Python extracts, chunks, validates, merges, freezes, and publishes artifacts. Model calls only create candidate paper facts, report sections, Humanizer rewrites, or targeted repairs. The repository-level `AGENTS.md` uses XML instruction bodies. Humanizer is pinned and constrained; all Humanizer output is revalidated. A pinned local spaCy English model identifies organizations in each narrative field, while frozen paper facts provide technical-term and prohibited-organization authority.

**Tech Stack:** Python 3.11+, Pydantic 2, JSON Schema Draft 2020-12 project subset, PyMuPDF, Jinja2, langid 1.1.6, spaCy 3.8.x, `en_core_web_sm` 3.8.0, pytest, Typst, Markdown/XML prompt assets, SQLite.

## Global Constraints

- Final rendering remains structured content -> Python -> Typst -> PDF. Do not add HTML or CSS rendering.
- The output language is frozen at run start. The current supported value is exactly `English`.
- Validate language per title, paragraph, list item, table cell, caption, and conclusion field. Do not classify the whole report as one text block.
- Short foreign titles and phrases are forbidden. Exact frozen names, the exact primary organization, approved abbreviations, model IDs, codes, and mathematical symbols may retain original spelling.
- Forbid all English personal-pronoun families: first person, second person, and human third person. Allow only impersonal `it`, `its`, `this`, `that`, `these`, `those`, and `which`.
- Models never choose styles, fonts, page margins, skeletons, columns, title geometry, random seeds, database actions, state transitions, Typst compilation outcomes, PDF validity, or final delivery.
- Model output is a candidate artifact. Only Python validates, freezes, publishes, repairs, advances state, commits/releases names, or delivers PDF.
- Paper-reading model calls receive one deterministic cleaned chunk. They do not receive the full run history, style registry, Typst source, or unrelated report sections.
- Humanizer receives only bounded English narrative content and frozen constraints. It cannot add, remove, merge, infer, or alter facts, organizations, quantities, dates, source metadata, structure, or identifiers.
- Use `blader/humanizer` version `2.8.2` at commit `1b48564898e999219882660237fde01bf4843a0f`, MIT license.
- Use spaCy `>=3.8,<3.9` and `en_core_web_sm==3.8.0`; preflight must fail closed when the pinned model is unavailable or the installed version differs.
- Preserve current uncommitted Task 8 TDD work in `project_report/report/validate.py` and `tests/unit/test_report_ir.py`. Do not reset, discard, or overwrite it.
- Complete Task 8 with both spec-compliant and code-quality-approved review verdicts before starting original Task 9.

---

### Task 1: Stabilize the Dirty Semantic TDD State with Pinned NLP, Language, Pronoun, and Quantity Gates

**Files:**
- Modify: `pyproject.toml`
- Modify: `project_report/models/input.py`
- Modify: `project_report/input/validate.py`
- Modify: `project_report/config.py`
- Create: `project_report/nlp/__init__.py`
- Create: `project_report/nlp/entities.py`
- Create: `project_report/nlp/preflight.py`
- Modify: `project_report/report/validate.py`
- Modify: `project_report/report/repair.py`
- Modify: `assets/prompts/common/output-contract.md`
- Modify: `tests/unit/test_input_and_budget.py`
- Modify: `tests/unit/test_report_ir.py`
- Create: `tests/unit/test_entity_recognition.py`
- Create: `tests/integration/test_nlp_preflight.py`
- Modify: `tests/integration/test_section_repair.py`

**Interfaces:**
- Produces: `ReportRequest.output_language: Literal["English"]`.
- Produces: `validate_personal_pronouns(text: str) -> tuple[str, ...]`.
- Extends: `validate_visible_text(text, *, language_exemptions=(), output_language="English")`.
- Produces: `DetectedEntity(text, label, start, end)` and protocol `EntityRecognizer.recognize(text)`.
- Produces: `SpacyEntityRecognizer(model_name="en_core_web_sm")`.
- Extends: `ReportValidationContext.allowed_technical_terms: tuple[str, ...]`.
- Extends: `validate_report_ir(report: ReportIR, *, context: ReportValidationContext, entity_recognizer: EntityRecognizer) -> ValidationReport`; production callers must supply the recognizer.
- Adds section-local repair error: `PERSONAL_PRONOUN_FORBIDDEN`.

- [ ] **Step 1: Preserve and inspect the inherited dirty TDD state**

Run:

```powershell
git status --short
git diff -- project_report/report/validate.py tests/unit/test_report_ir.py
python -m pytest tests/unit/test_report_ir.py -q
```

Expected: the two inherited files remain modified; the consolidated semantic group has the previously recorded 26-pass/12-fail result. Save the diff path in `.superpowers/sdd/task-8-report.md`; do not reset it.

- [ ] **Step 2: Write failing selected-language and pronoun tests**

Add tests equivalent to the following, while preserving the inherited language/time/author tests and organization/quantity RED cases:

```python
class FakeEntityRecognizer:
    def __init__(self, orgs: tuple[str, ...]) -> None:
        self._orgs = orgs

    def recognize(self, text: str) -> tuple[DetectedEntity, ...]:
        entities: list[DetectedEntity] = []
        for organization in self._orgs:
            start = text.find(organization)
            if start >= 0:
                entities.append(
                    DetectedEntity(
                        text=organization,
                        label="ORG",
                        start=start,
                        end=start + len(organization),
                    )
                )
        return tuple(entities)


def test_report_request_freezes_english_output_language(tmp_path: Path) -> None:
    request = ReportRequest(
        name="Avery Cole",
        organization="Northbridge Systems",
        position="Validation Engineer",
        work_content="Controller validation",
        team_position=1,
        total_words=1200,
        pdf_path=tmp_path / "paper.pdf",
        output_language="English",
    )
    assert request.output_language == "English"


@pytest.mark.parametrize(
    "text",
    (
        "We validate the controller.",
        "You can inspect the result.",
        "They verify the boundary.",
        "Her role covers validation.",
    ),
)
def test_visible_text_rejects_personal_pronouns(text: str) -> None:
    assert "PERSONAL_PRONOUN_FORBIDDEN" in validate_visible_text(text).error_codes


@pytest.mark.parametrize(
    "text",
    (
        "The controller validates it.",
        "This architecture isolates the boundary.",
        "The method, which uses bounded checks, remains stable.",
    ),
)
def test_visible_text_allows_impersonal_references(text: str) -> None:
    assert "PERSONAL_PRONOUN_FORBIDDEN" not in validate_visible_text(text).error_codes


@pytest.mark.parametrize(
    "text",
    (
        "Google wrote the report.",
        "Google can advise the team.",
        "The system chose Google Cloud.",
    ),
)
def test_report_rejects_position_independent_external_organizations(text: str) -> None:
    recognizer = FakeEntityRecognizer(orgs=("Google", "Google Cloud"))
    base = _report()
    report = base.model_copy(
        update={
            "conclusion": base.conclusion.model_copy(
                update={"paragraphs": (text,)}
            )
        }
    )
    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report,
        context=_context(),
        entity_recognizer=recognizer,
    ).error_codes


def test_quantity_scanner_ignores_non_quantitative_idioms() -> None:
    assert quantitative_tokens("The module doubles as a controller.") == ()
    assert quantitative_tokens("The method avoids the need to think twice.") == ()
```

- [ ] **Step 3: Run RED tests**

Run:

```powershell
python -m pytest tests/unit/test_input_and_budget.py tests/unit/test_entity_recognition.py tests/unit/test_report_ir.py -k "output_language or personal_pronoun or impersonal or organization or quantity_idiom" -v
```

Expected: FAIL because `ReportRequest.output_language`, the pronoun error, the recognizer boundary, and idiom filtering do not exist or remain incomplete.

- [ ] **Step 4: Declare and preflight the pinned offline NLP dependency**

Add exactly:

```toml
"spacy>=3.8,<3.9",
"en-core-web-sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl",
```

`verify_nlp_runtime()` must use `importlib.metadata.version("en-core-web-sm")` and fail unless the installed model version is exactly `3.8.0`. Do not load spaCy at module import time.

Install the pinned project dependencies before running NLP tests:

```powershell
python -m pip install -e '.[test]'
```

Implement the injected boundary:

```python
class EntityRecognizer(Protocol):
    def recognize(self, text: str) -> tuple[DetectedEntity, ...]:
        raise NotImplementedError


class SpacyEntityRecognizer:
    def __init__(self, model_name: str = "en_core_web_sm") -> None:
        self._nlp = spacy.load(model_name, disable=("parser", "lemmatizer"))

    def recognize(self, text: str) -> tuple[DetectedEntity, ...]:
        return tuple(
            DetectedEntity(
                text=ent.text,
                label=ent.label_,
                start=ent.start_char,
                end=ent.end_char,
            )
            for ent in self._nlp(text).ents
            if ent.label_ in {"ORG", "PERSON", "PRODUCT"}
        )
```

- [ ] **Step 5: Add the frozen field and deterministic pronoun scanner**

Implement the field exactly:

```python
from typing import Literal

class ReportRequest(BaseModel):
    model_config = ConfigDict(frozen=True)
    # existing fields remain unchanged
    output_language: Literal["English"] = "English"
```

Add a whole-token, case-insensitive personal-pronoun pattern. Do not ban impersonal `it`, `its`, `this`, `that`, `these`, `those`, or `which`:

```python
_PERSONAL_PRONOUN_PATTERN = re.compile(
    r"\b(?:i|me|my|mine|myself|we|us|our|ours|ourselves|"
    r"you|your|yours|yourself|yourselves|"
    r"he|him|his|himself|she|her|hers|herself|"
    r"they|them|their|theirs|themselves)\b",
    re.IGNORECASE,
)

def validate_personal_pronouns(text: str) -> tuple[str, ...]:
    return tuple(match.group(0) for match in _PERSONAL_PRONOUN_PATTERN.finditer(text))
```

Emit one stable issue code per field. Add that code to `_SECTION_LOCAL_REPAIR_CODES` so repaired replacements rerun the same authoritative section validation.

- [ ] **Step 6: Remove whole-field language shortcuts while preserving explicit exemptions**

Integrate the inherited passing language/time/author changes. Language exemptions must be exact frozen spans and token-level technical codes, never “accept the whole field because it is uppercase or begins with a technical phrase.” Keep these tests green:

```text
PROJET TECHNIQUE -> reject
VALIDACION TECNICA -> reject
Die casting mejora validación. -> reject
Machine Learning proyecto técnico. -> reject
Neural Networks support inference. -> allow
José García -> allow only when supplied as a frozen identity exemption
Société Générale -> allow only when it is the exact frozen primary organization
```

Update `output-contract.md` to use XML with the literal frozen value `<selected_language>English</selected_language>`. Multilingual prompt templating is outside this plan; `ReportRequest.output_language` exists to make the current authority explicit and immutable.

- [ ] **Step 7: Replace verb-shaped organization detection and finish quantity idioms**

For each visible field, use the injected recognizer. Reject any detected `ORG` or organization-like `PRODUCT` unless normalized text equals the exact primary organization. Exact frozen team names may be allowed as `PERSON`. Allow a recognized span only when it exactly matches `ReportValidationContext.allowed_technical_terms`. Never authorize generated roles, titles, modules, or table headers.

Retain deterministic exact checks for organizations listed in `TechnicalFacts.prohibited` when available. The recognizer is the position-independent safety gate for organizations invented after paper extraction.

Filter only non-quantitative idioms:

```text
doubles as a controller -> no token
think twice -> no token
```

Keep actual claims such as `output doubled`, `doubling throughput`, and `runs twice per cycle` as complete quantitative tokens requiring allowlist support.

- [ ] **Step 8: Run focused and full verification**

Run:

```powershell
python -m pytest tests/unit/test_input_and_budget.py tests/unit/test_entity_recognition.py tests/integration/test_nlp_preflight.py tests/unit/test_report_ir.py tests/integration/test_section_repair.py -q
python -m pytest -q
python -m compileall -q project_report tests
git diff --check
```

Expected: all inherited semantic probes and the full repository pass. The worktree may contain only the intended Task 1 changes.

- [ ] **Step 9: Commit**

```powershell
git add pyproject.toml project_report/models/input.py project_report/input/validate.py project_report/config.py project_report/nlp project_report/report/validate.py project_report/report/repair.py assets/prompts/common/output-contract.md tests/unit/test_input_and_budget.py tests/unit/test_entity_recognition.py tests/integration/test_nlp_preflight.py tests/unit/test_report_ir.py tests/integration/test_section_repair.py
git commit -m "feat: enforce frozen narrative and organization policy"
```

---

### Task 2: Distill Paper Chunks into Candidate Fact Artifacts

**Files:**
- Modify: `project_report/paper/models.py`
- Modify: `project_report/paper/facts.py`
- Create: `project_report/paper/chunks.py`
- Create: `project_report/paper/ingestion.py`
- Modify: `assets/prompts/tasks/paper-distillation.md`
- Modify: `assets/prompts/schemas/paper-facts.schema.json`
- Create: `tests/unit/test_paper_chunks.py`
- Modify: `tests/integration/test_paper_facts.py`
- Create: `tests/integration/test_paper_ingestion.py`

**Interfaces:**
- Produces: `PaperChunk`, `PaperChunkResult`, `PaperIngestionReport`.
- Produces: `chunk_cleaned_paper(paper: CleanedPaper, max_words: int = 6000, overlap_words: int = 200) -> tuple[PaperChunk, ...]`.
- Produces: `build_chunk_fact_prompt(chunk: PaperChunk) -> ComposedPrompt`.
- Produces: `merge_chunk_facts(paper: CleanedPaper, candidates: Sequence[PaperChunkResult]) -> tuple[TechnicalFacts, PaperIngestionReport]`.
- Extends: `TechnicalFacts.technical_terms` and `ProhibitedPaperMetadata.organizations`.

- [ ] **Step 1: Write failing chunking and merge tests**

Use exact assertions:

```python
def sample_cleaned_paper() -> CleanedPaper:
    return CleanedPaper(
        source_path=Path("paper.pdf"),
        source_sha256="a" * 64,
        pages=(
            CleanedPage(page_number=1, text="Finite Element Analysis validates the controller boundary."),
            CleanedPage(page_number=2, text="Eastlake Research Institute authored the source paper."),
        ),
    )


def empty_prohibited(*, organizations: tuple[str, ...] = ()) -> ProhibitedPaperMetadata:
    return ProhibitedPaperMetadata(
        paper_title=None,
        authors=(),
        affiliations=(),
        organizations=organizations,
        doi=None,
        publication_details=(),
        dates=(),
        references_citations=(),
        patents_ip_identifiers=(),
        formulas_equations=(),
        figure_table_content_captions=(),
    )


def sample_chunk_results(chunks: tuple[PaperChunk, ...]) -> tuple[PaperChunkResult, ...]:
    return tuple(
        PaperChunkResult(
            chunk_id=chunk.chunk_id,
            chunk_index=chunk.chunk_index,
            technical_facts=(
                TechnicalFact(
                    fact_id=f"fact-{chunk.chunk_index}",
                    category="methods",
                    statement="Finite Element Analysis validates the controller boundary.",
                    source_pages=(chunk.source_pages[0],),
                    confidence=1.0,
                    allowed_for_report=True,
                ),
            ),
            technical_terms=("Finite Element Analysis",),
            organizations=("Eastlake Research Institute",),
            prohibited=empty_prohibited(
                organizations=("Eastlake Research Institute",)
            ),
        )
        for chunk in chunks
    )


def test_chunks_preserve_page_provenance_and_bounded_overlap() -> None:
    chunks = chunk_cleaned_paper(sample_cleaned_paper(), max_words=12, overlap_words=2)
    assert len(chunks) >= 2
    assert tuple(chunk.chunk_index for chunk in chunks) == tuple(range(len(chunks)))
    assert all(chunk.source_sha256 == "a" * 64 for chunk in chunks)
    assert all(chunk.source_pages for chunk in chunks)


def test_merge_separates_technical_terms_and_organizations() -> None:
    paper = sample_cleaned_paper()
    chunks = chunk_cleaned_paper(paper, max_words=12, overlap_words=2)
    facts, report = merge_chunk_facts(paper, sample_chunk_results(chunks))
    assert "Finite Element Analysis" in facts.technical_terms
    assert "Eastlake Research Institute" in facts.prohibited.organizations
    assert all(fact.allowed_for_report is True for fact in facts.facts)
    assert report.candidate_count == 2
```

- [ ] **Step 2: Run RED tests**

```powershell
python -m pytest tests/unit/test_paper_chunks.py tests/integration/test_paper_ingestion.py -v
```

Expected: import/attribute failures because chunk models and functions do not exist.

- [ ] **Step 3: Add closed models**

Implement closed, frozen models:

```python
class PaperChunk(PaperModel):
    chunk_id: str
    chunk_index: int = Field(ge=0)
    source_sha256: str
    source_pages: tuple[PositiveInt, ...] = Field(min_length=1)
    text: str = Field(min_length=1)


class PaperChunkResult(PaperModel):
    chunk_id: str
    chunk_index: int = Field(ge=0)
    technical_facts: tuple[TechnicalFact, ...]
    technical_terms: tuple[str, ...]
    organizations: tuple[str, ...]
    prohibited: ProhibitedPaperMetadata


class PaperIngestionReport(PaperModel):
    source_sha256: str
    chunk_count: int = Field(ge=1)
    candidate_count: int = Field(ge=1)
    accepted_fact_count: int = Field(ge=0)
    duplicate_fact_count: int = Field(ge=0)
```

Add required `organizations` to `ProhibitedPaperMetadata` and required `technical_terms` to `TechnicalFacts`. Update every fixture and the static JSON schema so runtime and static schemas remain closed and identical.

- [ ] **Step 4: Implement deterministic chunking**

Chunk only Python-cleaned page text. Preserve page order, use deterministic whitespace tokenization, and compute `chunk_id` from source hash, chunk index, page list, and exact chunk text. Reject `max_words <= 0`, `overlap_words < 0`, and `overlap_words >= max_words`.

- [ ] **Step 5: Convert the paper-distillation prompt body to XML**

The prompt must contain:

```xml
<paper_distillation_task>
  <source_scope>One cleaned, page-aware paper chunk.</source_scope>
  <allowed_output>Technical facts, technical terms, and prohibited metadata.</allowed_output>
  <forbidden_output>Report prose, layout instructions, inferred organizations, and Humanizer output.</forbidden_output>
  <provenance_rule>Every accepted fact requires source pages from this chunk.</provenance_rule>
  <response_contract>Return only the supplied JSON Schema.</response_contract>
</paper_distillation_task>
```

- [ ] **Step 6: Implement fail-closed deterministic merge**

Sort candidates by `chunk_index`, verify one result per chunk, verify every fact page exists in that chunk, reject duplicate chunk IDs, deduplicate exact normalized fact statements while preserving the earliest fact ID, union/sort technical terms and prohibited metadata, and create a frozen `TechnicalFacts` result.

- [ ] **Step 7: Run focused and full verification**

```powershell
python -m pytest tests/unit/test_paper_chunks.py tests/integration/test_paper_facts.py tests/integration/test_paper_ingestion.py -q
python -m pytest -q
python -m compileall -q project_report tests
git diff --check
```

- [ ] **Step 8: Commit**

```powershell
git add project_report/paper assets/prompts/tasks/paper-distillation.md assets/prompts/schemas/paper-facts.schema.json tests/unit/test_paper_chunks.py tests/integration/test_paper_facts.py tests/integration/test_paper_ingestion.py
git commit -m "feat: distill papers through bounded candidate chunks"
```

---

### Task 3: Connect Frozen Paper Authority to Report Validation

**Files:**
- Modify: `project_report/paper/ingestion.py`
- Modify: `project_report/report/validate.py`
- Modify: `project_report/report/generate.py`
- Modify: `tests/unit/test_report_ir.py`
- Modify: `tests/integration/test_paper_ingestion.py`

**Interfaces:**
- Produces: `validation_context_from_frozen_inputs(request, budget, strategies, technical_facts) -> ReportValidationContext`.
- Populates: `allowed_fact_ids`, complete quantitative claims, `allowed_technical_terms`, and prohibited organizations from frozen `TechnicalFacts`.

- [ ] **Step 1: Write failing frozen-authority wiring tests**

```python
def test_context_uses_only_frozen_paper_authority() -> None:
    prohibited = ProhibitedPaperMetadata(
        paper_title=None,
        authors=(),
        affiliations=(),
        organizations=("Eastlake Research Institute",),
        doi=None,
        publication_details=(),
        dates=(),
        references_citations=(),
        patents_ip_identifiers=(),
        formulas_equations=(),
        figure_table_content_captions=(),
    )
    technical_facts = TechnicalFacts(
        facts=(),
        technical_terms=("Finite Element Analysis",),
        prohibited=prohibited,
    )
    base = _context()
    context = validation_context_from_frozen_inputs(
        request=base.request,
        budget=base.word_budget,
        strategies=base.strategies,
        technical_facts=technical_facts,
    )
    assert context.allowed_technical_terms == ("Finite Element Analysis",)
    assert "Eastlake Research Institute" in context.forbidden_source_fragments
```

Also retain the inherited controls for `Green fields`, `May flowers`, and `Operational complexity`.

- [ ] **Step 2: Run RED tests**

```powershell
python -m pytest tests/integration/test_paper_ingestion.py tests/unit/test_report_ir.py -k "frozen_authority or technical_terms or prohibited_organizations" -v
```

Expected: FAIL because no frozen-input context builder connects paper authority to report validation.

- [ ] **Step 3: Implement the context builder**

The builder must derive all authority from frozen inputs. It must not read model-generated section titles, modules, table headers, or roles. Normalize/sort values deterministically and include every paper organization in forbidden fragments.

- [ ] **Step 4: Run focused and full tests**

```powershell
python -m pytest tests/integration/test_paper_ingestion.py tests/unit/test_report_ir.py -q
python -m pytest -q
python -m compileall -q project_report tests
git diff --check
```

Expected: source technical terms prevent NER false positives; paper organizations are rejected; all Task 1 semantic probes remain green.

- [ ] **Step 5: Commit**

```powershell
git add project_report/paper/ingestion.py project_report/report/validate.py project_report/report/generate.py tests/integration/test_paper_ingestion.py tests/unit/test_report_ir.py
git commit -m "feat: connect frozen paper authority to report validation"
```

---

### Task 4: Install and Route the Audited Humanizer Skill with XML AGENTS.md

**Files:**
- Create: `AGENTS.md`
- Create: `references/humanizer-pin.json`
- Create: `assets/prompts/common/humanizer-policy.xml`
- Create: `tests/integration/test_agent_and_humanizer_contract.py`
- External install: `$CODEX_HOME/skills/humanizer/SKILL.md`

**Interfaces:**
- Produces repository routing contract in `AGENTS.md`.
- Produces immutable Humanizer pin metadata.
- Produces XML runtime override policy.

- [ ] **Step 1: Write failing contract tests**

```python
def test_agents_routes_english_report_text_through_humanizer() -> None:
    repo_root = Path(__file__).parents[2]
    text = (repo_root / "AGENTS.md").read_text(encoding="utf-8")
    assert "<agent_instructions>" in text
    assert "<required_skill>humanizer</required_skill>" in text
    assert "<pronoun_policy" in text
    assert "<paper_ingestion_policy" in text


def test_humanizer_pin_is_exact() -> None:
    repo_root = Path(__file__).parents[2]
    payload = json.loads((repo_root / "references/humanizer-pin.json").read_text())
    assert payload == {
        "repository": "https://github.com/blader/humanizer.git",
        "version": "2.8.2",
        "commit": "1b48564898e999219882660237fde01bf4843a0f",
        "license": "MIT",
    }
```

- [ ] **Step 2: Run RED test**

```powershell
python -m pytest tests/integration/test_agent_and_humanizer_contract.py -v
```

Expected: FAIL because the files do not exist.

- [ ] **Step 3: Install the audited skill at the pinned commit**

Run:

```powershell
python 'C:\Users\Administrator\.codex\skills\.system\skill-installer\scripts\install-skill-from-github.py' --repo blader/humanizer --ref 1b48564898e999219882660237fde01bf4843a0f --path . --name humanizer
```

Expected: `$CODEX_HOME/skills/humanizer/SKILL.md` exists. Record that the skill becomes discoverable on the next agent turn. Do not modify the installed upstream file.

- [ ] **Step 4: Create XML AGENTS.md and constrained policy**

`AGENTS.md` must route English final-report narrative creation, rewriting, repair, and review to Humanizer. It must exclude Python, Typst, JSON keys, schema identifiers, fact IDs, hashes, paths, and control fields. The project override must forbid personality, opinion, humor, personal pronouns, invented specifics, dates, additional organizations, source metadata, and quantity changes.

- [ ] **Step 5: Verify and commit**

```powershell
python -m pytest tests/integration/test_agent_and_humanizer_contract.py -q
python -m pytest -q
git diff --check
git add AGENTS.md references/humanizer-pin.json assets/prompts/common/humanizer-policy.xml tests/integration/test_agent_and_humanizer_contract.py
git commit -m "feat: route english reports through pinned humanizer"
```

---

### Task 5: Implement Schema-Preserving Humanizer Section Passes

**Files:**
- Create: `project_report/report/humanize.py`
- Create: `assets/prompts/humanizer/section-system.xml`
- Create: `assets/prompts/humanizer/section-user.xml`
- Modify: `project_report/report/generate.py`
- Modify: `project_report/prompts/validator.py`
- Create: `tests/integration/test_section_humanization.py`

**Interfaces:**
- Produces: `humanize_section(section_name: str, section: BaseSection, *, schema: Mapping[str, object], selected_language: Literal["English"], primary_organization: str, allowed_fact_ids: Collection[str], allowed_quantitative_claims: Collection[str], word_target: int, model_client: ModelClient, validation_context: ReportValidationContext, entity_recognizer: EntityRecognizer) -> BaseSection`.
- Produces exact model-visible payload keys: `section`, `schema`, `selected_language`, `primary_organization`, `allowed_fact_ids`, `allowed_quantitative_claims`, `word_target`, `pronoun_policy`.

- [ ] **Step 1: Write failing Humanizer preservation tests**

Cover exact-schema return, no extra output, same section type, no pronouns, unchanged fact IDs, unchanged quantities, exact organization, no dates, and revalidation after rewrite.

```python
class RecordingModelClient:
    def __init__(self, response: object) -> None:
        self.response = response
        self.prompts: list[ComposedPrompt] = []

    def generate(self, prompt: ComposedPrompt) -> object:
        self.prompts.append(prompt)
        return self.response


class FakeEntityRecognizer:
    def __init__(self, orgs: tuple[str, ...]) -> None:
        self._orgs = orgs

    def recognize(self, text: str) -> tuple[DetectedEntity, ...]:
        return tuple(
            DetectedEntity(
                text=organization,
                label="ORG",
                start=text.index(organization),
                end=text.index(organization) + len(organization),
            )
            for organization in self._orgs
            if organization in text
        )


@pytest.fixture
def conclusion_section() -> ConclusionSection:
    return ConclusionSection(
        section_title="Conclusion",
        paragraphs=("The controller validates the system.",),
        numbered_items=(),
        used_fact_ids=(),
    )


@pytest.fixture
def conclusion_schema() -> dict[str, object]:
    repo_root = Path(__file__).parents[2]
    return json.loads(
        (repo_root / "assets/prompts/schemas/conclusion.schema.json").read_text(
            encoding="utf-8"
        )
    )


@pytest.fixture
def entity_recognizer() -> EntityRecognizer:
    return FakeEntityRecognizer(orgs=())


@pytest.fixture
def report_validation_context() -> ReportValidationContext:
    request = ReportRequest(
        name="Iris Vale",
        organization="Northbridge Systems",
        position="Research Lead",
        work_content="Applied research and system validation.",
        team_position=1,
        total_words=120,
        pdf_path=Path("paper.pdf"),
        output_language="English",
    )
    budget = WordBudget(
        total=120,
        executive_summary=20,
        background_goals=30,
        team=10,
        technical_solution=30,
        outcomes=20,
        conclusion=10,
    )
    strategy = WritingStrategy(
        strategy_id="technical_solution_001",
        source_node="17683823302440",
        source_index=1,
        prompt_instruction="Use a continuous technical flow.",
        table_mode="forbidden",
        table_count=0,
        numbering_mode="forbidden",
        structure_family="continuous_flow",
    )
    strategies = WritingStrategySelection(
        background_goal=strategy,
        goal_presentation=strategy,
        technical_solution=strategy,
        outcomes=strategy,
    )
    prohibited = ProhibitedPaperMetadata(
        paper_title=None,
        authors=(),
        affiliations=(),
        organizations=(),
        doi=None,
        publication_details=(),
        dates=(),
        references_citations=(),
        patents_ip_identifiers=(),
        formulas_equations=(),
        figure_table_content_captions=(),
    )
    return validation_context_from_frozen_inputs(
        request=request,
        budget=budget,
        strategies=strategies,
        technical_facts=TechnicalFacts(
            facts=(),
            technical_terms=(),
            prohibited=prohibited,
        ),
    )


def test_humanizer_rejects_rewrite_that_adds_personal_pronoun(
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    client = RecordingModelClient(
        response={
            "section_title": "Conclusion",
            "paragraphs": ["We validate the system."],
            "numbered_items": [],
            "used_fact_ids": [],
        }
    )
    with pytest.raises(SectionHumanizationError, match="PERSONAL_PRONOUN_FORBIDDEN"):
        humanize_section(
            "conclusion",
            conclusion_section,
            schema=conclusion_schema,
            selected_language="English",
            primary_organization="Northbridge Systems",
            allowed_fact_ids=(),
            allowed_quantitative_claims=(),
            word_target=4,
            model_client=client,
            validation_context=report_validation_context,
            entity_recognizer=entity_recognizer,
        )


def test_humanizer_exposes_exact_payload_keys(
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    client = RecordingModelClient(
        response={
            "section_title": "Conclusion",
            "paragraphs": ["The controller validates the system."],
            "numbered_items": [],
            "used_fact_ids": [],
        }
    )
    humanize_section(
        "conclusion",
        conclusion_section,
        schema=conclusion_schema,
        selected_language="English",
        primary_organization="Northbridge Systems",
        allowed_fact_ids=(),
        allowed_quantitative_claims=(),
        word_target=5,
        model_client=client,
        validation_context=report_validation_context,
        entity_recognizer=entity_recognizer,
    )
    assert set(json.loads(client.prompts[0].user)) == {
        "section", "schema", "selected_language", "primary_organization",
        "allowed_fact_ids", "allowed_quantitative_claims", "word_target",
        "pronoun_policy",
    }
```

- [ ] **Step 2: Run RED tests**

```powershell
python -m pytest tests/integration/test_section_humanization.py -v
```

Expected: import failure because `humanize_section` does not exist.

- [ ] **Step 3: Implement the XML prompt and exact payload**

The system XML must state that upstream Humanizer pattern guidance is subordinate to project locks. The model returns one JSON object matching the supplied section schema, without draft/audit/final wrapper text.

- [ ] **Step 4: Parse and revalidate the complete replacement**

Call the same project JSON Schema validator used by generation/repair, instantiate the exact section model, verify unchanged `used_fact_ids`, run `validate_section`, then run language/pronoun/organization/quantity/source/time checks with the provided frozen context and entity recognizer. Any error raises `SectionHumanizationError`; never return a partial rewrite.

- [ ] **Step 5: Run focused and full tests**

```powershell
python -m pytest tests/integration/test_section_humanization.py tests/integration/test_section_generation.py tests/unit/test_report_ir.py -q
python -m pytest -q
python -m compileall -q project_report tests
git diff --check
```

- [ ] **Step 6: Commit**

```powershell
git add project_report/report/humanize.py project_report/report/generate.py project_report/prompts/validator.py assets/prompts/humanizer tests/integration/test_section_humanization.py
git commit -m "feat: humanize english sections under frozen constraints"
```

---

### Task 6: Orchestrate Bounded Paper Subagent Calls and Candidate Artifacts

**Files:**
- Modify: `project_report/paper/ingestion.py`
- Modify: `project_report/workflow/artifacts.py`
- Create: `project_report/workflow/model_services.py`
- Create: `tests/integration/test_paper_subagent_artifacts.py`
- Create: `tests/integration/test_model_context_boundaries.py`

**Interfaces:**
- Produces protocol: `PaperDistillationClient.generate(prompt: ComposedPrompt) -> str`.
- Produces: `distill_paper(paper: CleanedPaper, *, client: PaperDistillationClient, artifact_store: ArtifactStore, max_workers: int = 4) -> TechnicalFacts`.
- Candidate files: `paper/chunks/{chunk-id}-candidate.json`.
- Frozen files: `paper/technical-facts.json`, `paper/prohibited-metadata.json`, `paper/extraction-report.json`.

- [ ] **Step 1: Write failing artifact and context tests**

Assert that each client call contains exactly one chunk, excludes unrelated pages, excludes style/Typst/team/report content, writes a candidate before merge, and returns only after the frozen files are atomically published.

- [ ] **Step 2: Run RED tests**

```powershell
python -m pytest tests/integration/test_paper_subagent_artifacts.py tests/integration/test_model_context_boundaries.py -v
```

- [ ] **Step 3: Implement bounded parallel candidate generation**

Use `ThreadPoolExecutor(max_workers=min(max_workers, len(chunks)))`. Preserve deterministic merge order by sorting completed results by `chunk_index`; never rely on completion order. A failed chunk cancels publication and leaves attempt artifacts for audit.

- [ ] **Step 4: Implement atomic candidate-to-frozen promotion**

Use existing task-local artifact semantics. Candidate outputs are immutable attempt files. Publish the three frozen files only after all chunk results validate and merge successfully. The model never receives write access to the artifact store.

- [ ] **Step 5: Run focused and full verification**

```powershell
python -m pytest tests/integration/test_paper_subagent_artifacts.py tests/integration/test_model_context_boundaries.py -q
python -m pytest -q
python -m compileall -q project_report tests
git diff --check
```

- [ ] **Step 6: Commit**

```powershell
git add project_report/paper/ingestion.py project_report/workflow/model_services.py project_report/workflow/artifacts.py tests/integration/test_paper_subagent_artifacts.py tests/integration/test_model_context_boundaries.py
git commit -m "feat: orchestrate bounded paper distillation calls"
```

---

### Task 7: Close Task 8 Review Gates and Resume the Original Plan

**Files:**
- Modify: `.superpowers/sdd/task-8-report.md`
- Modify: `.superpowers/sdd/progress.md`
- Review: all files changed since `18f2d1d`

**Interfaces:**
- Produces a clean, reviewed Task 8 boundary.
- Hands off to original Task 9 brief: `.superpowers/sdd/task-9-brief.md`.

- [ ] **Step 1: Run all Task 8 focused gates**

```powershell
python -m pytest tests/unit/test_report_ir.py tests/integration/test_section_generation.py tests/integration/test_section_repair.py tests/integration/test_section_humanization.py tests/unit/test_paper_chunks.py tests/integration/test_paper_ingestion.py tests/integration/test_paper_subagent_artifacts.py tests/unit/test_entity_recognition.py tests/integration/test_nlp_preflight.py tests/integration/test_agent_and_humanizer_contract.py -q
```

Expected: zero failures.

- [ ] **Step 2: Run repository and static gates**

```powershell
python -m pytest -q
python -m compileall -q project_report tests
git diff --check
git status --short
```

Expected: all tests pass; compile and diff checks exit 0; worktree is clean after the final task commit.

- [ ] **Step 3: Generate one full review package**

```powershell
& 'C:\Program Files\Git\bin\bash.exe' `
  '/c/Users/Administrator/.codeg/skills/subagent-driven-development/scripts/review-package' `
  18f2d1d HEAD `
  '/f/Project_Certification/project-report-pdf/.worktrees/implementation/.superpowers/sdd/review-18f2d1d..task8-final.diff'
```

- [ ] **Step 4: Obtain both required independent verdicts**

The reviewer must return:

```text
Spec Compliance: ✅
Critical: none
Important: none
Task quality: Approved
```

Any Critical or Important finding returns to the same implementer for TDD fixes and a fresh full-package re-review. Record Minor findings in the durable progress ledger.

- [ ] **Step 5: Mark Task 8 complete**

Compute `head7` with `git rev-parse --short HEAD`. Append a progress line by concatenating `Task 8: complete (commits 18f2d1d..`, the command's seven-character output, and `, review clean)`. Update the active plan to Task 9, and keep `.superpowers` bookkeeping out of unrelated product commits unless already tracked by the repository.

- [ ] **Step 6: Start original Task 9 only after the gate is clean**

Read `.superpowers/sdd/task-9-brief.md` and dispatch one fresh Task 9 implementer. Tasks 9–13 remain deterministic Python/Typst runtime work; subagents are development workers only.
