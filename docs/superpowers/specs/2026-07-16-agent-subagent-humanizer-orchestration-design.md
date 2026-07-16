# Agent, Subagent, and English Humanization Architecture

## Status

Approved design inputs:

- The report pipeline is structured content to Python to Typst to PDF. It is not an HTML/CSS renderer.
- The output language selected at the beginning of a run is frozen and is the only narrative language allowed in the final report.
- English narrative must use an impersonal technical-report voice. Personal pronouns are forbidden; impersonal references such as `it`, `its`, `this`, `that`, `these`, `those`, and `which` are allowed.
- English report text must pass through the `blader/humanizer` skill under project-specific safety overrides.
- Agent-facing instructions must use XML prompt bodies.
- Paper reading should be delegated to bounded subagents that return compact structured artifacts instead of pasting paper text into the coordinator context.
- Model output is always a candidate artifact. Only Python can validate, freeze, publish, repair, advance workflow state, operate the name database, or release the final PDF.

## Goals

1. Reduce peak context by preventing the top-level coordinator and downstream section generators from repeatedly reading the complete paper.
2. Separate paper facts from paper metadata before report generation.
3. Use the Humanizer skill for English narrative without allowing it to change facts, quantities, organizations, identifiers, structure, language, or report voice.
4. Keep style selection, Typst rendering, compilation, state transitions, and final PDF validation deterministic.
5. Make every model call narrow, schema-bound, auditable, retryable, and replaceable.
6. Preserve exact user inputs, especially the primary organization, user name, position, ordering, word budget, selected language, and selected style controls.

## Non-goals

- Models do not choose styles, fonts, page margins, skeletons, columns, title geometry, or Typst components.
- Models do not write or patch global Typst assets directly.
- Models do not validate or approve the final PDF.
- Humanizer does not add personality, opinion, first-person voice, examples, evidence, dates, organizations, or quantitative claims.
- Subagents do not receive database write access or workflow-state mutation authority.
- The coordinator does not keep the paper, all report sections, the style registry, Typst source, and diagnostic history in one conversation context.

## Top-level architecture

```text
User inputs
    |
Python validates and freezes ReportRequest / RunState
    |
Python extracts and cleans PDF text with page/span provenance
    |
Paper chunk subagents -> candidate fact artifacts
    |
Python validates, merges, deduplicates, and freezes TechnicalFacts
    |
Independent narrow model calls
    |-- business-context candidate
    |-- fictional-name candidates
    |-- optional team narrative candidate
    `-- five report section candidates
            |
    constrained Humanizer pass per English narrative field
            |
Python validates schema, language, pronouns, facts, organizations,
quantities, time prohibitions, source boundaries, and word budgets
            |
targeted per-section repair when locally verifiable
            |
Python freezes ReportIR and selects frozen style
            |
Python serializes data; Typst renders and compiles
            |
Python validates PDF content and geometry
            |
Only the validated PDF is delivered
```

## AGENTS.md XML contract

The repository root will contain `AGENTS.md`. Markdown may be used only for a short file title and routing note. Instruction bodies must be XML.

Required top-level XML groups:

```xml
<agent_instructions>
  <project_architecture />
  <skill_routing />
  <language_policy />
  <pronoun_policy />
  <paper_ingestion_policy />
  <humanizer_policy />
  <model_authority />
  <deterministic_authority />
  <validation_order />
  <development_process />
</agent_instructions>
```

The routing section must require Humanizer when English narrative intended for the final report is created, rewritten, repaired, or reviewed. It must explicitly exclude Python, Typst, JSON keys, schema identifiers, fact IDs, model IDs, hashes, paths, and control fields.

## Humanizer integration

### Source and pin

- Repository: `https://github.com/blader/humanizer.git`
- Audited version: `2.8.2`
- Audited commit: `1b48564898e999219882660237fde01bf4843a0f`
- License: MIT

The upstream skill is Markdown-only and contains no executable scripts. Installation must pin the audited commit. The project records the version, commit, and license.

### Project override

The upstream skill is advisory. Project rules override any upstream guidance that would add personality, opinion, humor, first-person voice, invented detail, date information, named examples, or conversational language.

Humanizer receives one narrative field or one small coherent group of fields, never the full paper or complete run history. Its output must retain the original JSON shape and field identity.

Required constraints:

```xml
<humanizer_policy priority="critical">
  <selected_language>Use the frozen run language only.</selected_language>
  <fact_lock>Do not add, remove, merge, infer, or alter facts.</fact_lock>
  <organization_lock>Preserve the exact primary organization and introduce no other organization.</organization_lock>
  <quantity_lock>Preserve complete values, units, ratios, ranges, currencies, and multipliers.</quantity_lock>
  <time_lock>Introduce no date, duration, schedule, recurrence, chronology, or relative-time language.</time_lock>
  <source_lock>Introduce no author, affiliation, citation, publication metadata, formula, figure, table caption, or patent reference.</source_lock>
  <pronoun_lock>Use no personal pronouns.</pronoun_lock>
  <schema_lock>Return only the supplied JSON shape.</schema_lock>
  <voice>Use neutral, impersonal, professional technical-report prose.</voice>
</humanizer_policy>
```

Humanizer is followed by the complete authoritative validation stack. A Humanizer result never bypasses validation because it reads more naturally.

## Language and pronoun policy

### Language

- The selected language is frozen in `RunState` before any model call.
- Each title, subtitle, paragraph, list item, table cell, caption, and conclusion field is validated independently.
- No whole-report language classification is allowed because surrounding text can change a short field's verdict.
- Exact frozen names, the exact primary organization, model identifiers, approved abbreviations, codes, and mathematical symbols may retain their original spelling.
- Short foreign titles or phrases are not tolerated merely because they contain few words.
- A field that violates the selected language is repaired or rejected before Typst rendering.

### Pronouns

Forbidden English personal-pronoun families:

- First person: `I`, `me`, `my`, `mine`, `myself`, `we`, `us`, `our`, `ours`, `ourselves`.
- Second person: `you`, `your`, `yours`, `yourself`, `yourselves`.
- Third person: `he`, `him`, `his`, `himself`, `she`, `her`, `hers`, `herself`, `they`, `them`, `their`, `theirs`, `themselves`.

Allowed impersonal references: `it`, `its`, `this`, `that`, `these`, `those`, and `which`.

Repairs must replace a personal pronoun with the exact project, organization, system, component, method, team, role, or named person. Generic replacements such as `the user`, `the reader`, `someone`, or `one` are forbidden unless the frozen source facts require that actor.

## Paper ingestion subagents

### Deterministic preprocessing

Python performs file reading, PDF extraction, page numbering, header/footer removal, whitespace cleanup, chunking, overlap, and provenance assignment. A model never receives the original file handle or decides chunk boundaries.

Recommended chunk size is 4,000 to 8,000 tokens with bounded overlap. Each chunk carries page and character-span provenance.

### Subagent responsibilities

Each paper subagent receives one cleaned chunk, the paper-facts schema, the selected language, and the paper-use policy. It returns a candidate JSON artifact containing:

- technical facts with stable fact IDs and source spans;
- complete quantitative claims;
- technical terms;
- organizations detected in paper metadata or content;
- authors and affiliations;
- paper title and publication details;
- references and citations;
- patents, formulas, figure captions, and table captions;
- confidence and report-eligibility decisions.

The subagent must not produce report prose and must not call Humanizer.

### Merge and freeze

Python validates each candidate, rejects invalid source spans, merges overlapping facts, detects contradictions, deduplicates facts, separates permitted facts from prohibited metadata, and writes frozen artifacts:

```text
artifacts/paper/technical-facts.json
artifacts/paper/prohibited-metadata.json
artifacts/paper/extraction-report.json
```

The subagent's conversation response contains only status, counts, paths, hashes, and validation errors. It never returns the full paper or complete fact archive to the coordinator.

### Context reduction

Expected downstream context reduction is approximately 80% to 95% for long papers. A 30,000 to 80,000 token paper should normally become a 2,000 to 6,000 token frozen fact archive, and each section generator should receive only its relevant fact subset.

## Other runtime subagents

### Recommended

1. `paper-fact-distiller`: one bounded paper chunk to structured facts and prohibited metadata.
2. `business-context-classifier`: organization, position, work content, and an optional short domain summary to a strict `BusinessContext` candidate.
3. `fictional-name-candidate-generator`: constrained name candidates only; Python owns normalization, similarity, SQLite reservation, and concurrency.
4. Five section generators: executive summary, background/goals, technical solution, outcomes, and conclusion. Each receives only required frozen inputs.
5. `section-repairer`: one failed section and the existing exact six-key repair payload.
6. Conditional `typst-boundary-diagnostician`: only after deterministic compile repairs are exhausted; it proposes a candidate patch but cannot apply one.
7. Optional flagged-page visual diagnostician: analyzes only pages already rejected by deterministic PDF checks and cannot approve the PDF.

### Conditional

Team role and responsibility prose may use a model only if deterministic templates do not meet quality requirements. Python still owns team size, order, user position, organization, academic/corporate role rules, and database reservations.

### Not runtime model tasks

- Style registry migration and loading.
- Seed derivation, random selection, style assembly, compatibility export, or skeleton routing.
- Typst escaping, serialization, component dispatch, skeleton selection, or source building.
- Compilation commands, diagnostic parsing, patch allowlists, patch application, or frozen-hash checks.
- PDF content, geometry, table, column, blank-page, or final acceptance decisions.
- Workflow state transitions, artifact publication, cleanup, name commit/release, or final delivery.
- Random style sampling and fault-injection success criteria.

## Organization authority

The paper-ingestion layer removes and records source organizations before report generation. This substantially reduces leakage but does not by itself prevent a later model or Humanizer call from inventing an organization absent from the paper.

The final organization gate therefore uses three authorities:

1. exact frozen primary organization and verified team names;
2. frozen technical terms extracted from source facts;
3. a pinned offline English POS/NER model for position-independent organization/entity detection.

The POS/NER model is local and version-pinned. Its package/model version and asset hash are recorded in preflight and the run manifest. It receives only the current narrative field, not the paper or run history. Any detected organization other than the exact primary organization causes field rejection and targeted repair.

This final NER gate is required because source-only filtering cannot detect a later hallucination such as `Google` when the paper never mentioned Google.

## Artifact and context contract

Every model call writes a candidate artifact before validation. Python promotes it to a frozen artifact only after all relevant checks pass.

```text
candidate -> schema validation -> semantic validation -> hash -> frozen artifact
```

Subagents receive paths or small serialized subsets. They do not inherit the coordinator conversation. Development subagents use file handoffs and return only status, commit, tests, and concerns.

No subagent receives authority to:

- modify another subagent's frozen artifact;
- publish final artifacts;
- change seed, style, skeleton, language, word budget, or primary organization;
- release or commit reserved names;
- skip validation or mark a PDF valid.

## Parallelism

Safe runtime parallelism:

- paper chunks after deterministic PDF cleaning;
- paper facts and base business-context classification when independent;
- five section candidates after all shared inputs are frozen;
- repairs for different sections, with Python applying them in fixed section order;
- visual diagnosis of different already-failed pages.

Required serialization:

- fact merge and freeze;
- name reservation and team assembly;
- state-machine transitions;
- style selection after content freeze;
- Typst build, compile attempts, patch application, and recompile;
- final PDF validation and delivery.

## Validation order

For each English narrative candidate:

1. JSON Schema and Pydantic closure.
2. Selected-language check per field.
3. Personal-pronoun prohibition.
4. Fact-ID and source-boundary validation.
5. Exact organization and NER gate.
6. Complete quantity-token allowlist.
7. No-date/no-time policy.
8. Word budget and writing-strategy constraints.
9. Humanizer-specific preservation audit.

Any failure rejects the candidate. Repair uses the same frozen inputs and reruns the complete applicable validation sequence.

## Error handling

- Invalid JSON, schema violations, timeouts, or model errors write an attempt artifact and do not mutate frozen state.
- Retries reuse identical frozen inputs and save each attempt separately.
- Paper chunk failure is isolated to the chunk; merge waits until all required chunks are valid or the workflow fails.
- Section failures are repaired locally only when the error can be verified with the six-key repair context.
- Report-level errors that cannot be verified by a section repair remain fail closed.
- Typst and PDF errors are resolved by deterministic code first. Model diagnostics are optional candidate advice only.

## Testing strategy

Required tests include:

- XML structure and mandatory routes in `AGENTS.md`.
- Humanizer version/commit pin and project override precedence.
- Humanizer cannot add facts, organizations, quantities, dates, pronouns, or schema fields.
- Selected-language enforcement on every narrative field type.
- Exact frozen identity and organization exemptions.
- Paper chunk provenance, deterministic merge, duplicate facts, conflicting facts, and prohibited metadata separation.
- Candidate-to-frozen artifact promotion and immutable hashes.
- Context contract: model prompts exclude the full paper, style registry, Typst source, and unrelated sections.
- Parallel section generation with deterministic assembly order.
- Six-key section repair and report-level fail-closed behavior.
- Pinned local NER detection of additional organizations and technical-term false-positive controls.
- Typst/PDF gates remain deterministic and do not call Humanizer or content models.

## Delivery sequence

1. Preserve and resolve the current Task 8 TDD work; do not discard unrelated validated changes.
2. Add the paper-ingestion/subagent and final organization-authority requirements to the implementation plan.
3. Install the audited Humanizer skill at the intended Codex scope and record the pin.
4. Create XML-based `AGENTS.md` and constrained runtime Humanizer prompt policy.
5. Implement paper subagent candidate artifacts and Python merge/freeze validation.
6. Connect source-derived technical terms and prohibited organizations to Task 8 validation.
7. Add the pinned local POS/NER final organization gate.
8. Complete Task 8 review before starting Task 9.
9. Continue Tasks 9–18 using the runtime/development subagent boundaries in this design.

## Acceptance criteria

- `AGENTS.md` exists and its instruction bodies are XML.
- English narrative creation and repair route through pinned Humanizer with project overrides.
- Final narrative contains only the selected language and no personal pronouns.
- Raw paper text is absent from downstream section and Humanizer prompts.
- Paper metadata and organizations are separated from report-eligible facts.
- Model outputs remain candidate artifacts until Python validation and freeze.
- Additional organizations introduced by either source material, content generation, or Humanizer are rejected.
- Style, Typst, workflow state, database actions, PDF validation, and final delivery remain deterministic.
- Task 8 has no unresolved Critical or Important review findings before Task 9 begins.
