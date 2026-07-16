# Task 8 Report: Report IR, Section Generation, Validation, and Targeted Repair

## Status

DONE

## Implementation summary

- Added a frozen, extra-forbidding content-only `ReportIR` with typed executive-summary, background/goals, technical-solution, outcomes, conclusion, and semantic table models.
- Reused the existing frozen `TeamComposition` and `TeamMember` models. Their configuration now rejects undeclared fields so `ReportIR` remains transitively schema-closed and cannot silently accept palette, layout, or other presentation controls through the team subtree.
- Kept report content separate from Task 9+ rendering concerns. The IR contains no palette, font, typography, page layout, columns, margins, Typst source, HTML, CSS, or presentation code.
- Replaced the five Task 6 response schemas with closed structured-section schemas matching the runtime section fields exactly, including closed nested table objects.
- Extended the existing prompt composer with `compose_prompt_spec()` while preserving the frozen `ComposedPrompt` contract. Normal generation validates prompt variables and honors the injected prompt registry; targeted repair uses the same composition pipeline with a separate immutable repair registry.
- Added `generate_section(section_id, context, prompt_registry, model_client)` for executive summary, background/goals, technical solution, outcomes, and conclusion. It normalizes Pydantic inputs, invokes a structured model client, enforces static schema-required fields and undeclared-field closure, and returns the exact typed section model.
- Added dual-strategy background generation: a frozen `WritingStrategySelection` is split into the exact eight-field `background_goal` and `goal_presentation` mappings. Direct context fields are also validated as actual `WritingStrategy` objects before prompt/model invocation.
- Added English word counting for contractions and hyphenated compounds, section bodies, the visible team table, and complete reports. Section headings, document titles, and provenance-only fact IDs are excluded from the allocated body count.
- Enforced the prompt contract's exact inclusive five-percent word tolerance using integer-only ceiling/floor arithmetic.
- Added deterministic validation reports and stable sorted/deduplicated error codes for table/numbering strategy violations, word-budget violations, organization changes, dates/timelines, Chinese text, prohibited source artifacts, invalid fact IDs, and unsupported quantitative tokens.
- Enforced frozen table and numbering modes without resolving, rerandomizing, or changing the selected strategy. Numbering detection covers structured items plus common numbered/lettered forms at the start of any line.
- Added exact organization locking through structural equality and conservative visible-text checks. Exact punctuation and possessives are accepted; short names such as `IBM Research` remain locked; strong explicit additions such as `Acme Corporation` are rejected; ordinary technical phrases such as `Control Systems`, `Validation Group`, and `Laboratory Systems` are not treated as organizations.
- Added contextual date detection that catches years, numeric dates, standalone quarters, durations, schedules, recurrence, relative-time language, updates, seasons in temporal context, and phase/timeline forms while avoiding the tested `May controller`, `June valve`, and `spring mechanism` false positives.
- Expanded Chinese detection across BMP ideographs, compatibility ideographs, ideographic zero, and supplementary CJK extension planes.
- Bounded fact usage with frozen allowed fact IDs and exact normalized quantitative-token equality. A value such as `20 percent` is not authorized by an allowed `120 percent` claim.
- Added targeted repair with exactly six model-visible inputs: failing section, supplied schema, allowed fact IDs, frozen strategy, word target, and validation errors. The model never receives unrelated frozen hashes or broader report state.
- Repair returns a complete replacement of the same section type, enforces the supplied schema, rejects new fact IDs, validates the replacement against the frozen strategy and exact word target, prevents unresolved quantitative errors, rejects report-level errors that cannot be verified from the authorized repair inputs, and guards unrelated hashes across model invocation, response parsing, validation, and return.

## TDD evidence

### Initial RED command

```text
python -m pytest tests/unit/test_report_ir.py tests/integration/test_section_generation.py tests/integration/test_section_repair.py -v
```

### Initial RED result

```text
collected 0 items / 3 errors
ERROR tests/unit/test_report_ir.py
ERROR tests/integration/test_section_generation.py
ERROR tests/integration/test_section_repair.py
ModuleNotFoundError: No module named 'project_report.report'
```

The initial failure was expected and attributable to the absent Task 8 package, not a fixture or syntax error.

### First GREEN result

```text
23 passed in 1.88s
```

### Audit/review regression cycles

Additional tests were added before each correction and observed failing for:

- exact static schema-required-field enforcement;
- goal-presentation tables conflicting with background narrative strategy metadata;
- visible organization variants with an otherwise exact team;
- title-summary document-title preservation;
- team/report word counting;
- hidden numbering inside narrative text;
- repair returning an unchanged date violation;
- hash mutation during response parsing rather than model invocation;
- quantitative substring authorization (`20 percent` versus `120 percent`);
- sentence punctuation and possessive organization false positives;
- short organization prefixes and explicit additional organizations;
- transitive team schema closure;
- supplementary-plane Chinese characters;
- malformed directly supplied goal-presentation strategy data;
- unresolved report-level repair errors and unverifiable repair codes;
- technical organization-suffix false positives.

Each regression was run RED before the corresponding production change, then rerun GREEN.

### Final focused command

```text
python -m pytest tests/unit/test_report_ir.py tests/integration/test_section_generation.py tests/integration/test_section_repair.py -v
```

### Final focused result

```text
collected 51 items
tests/unit/test_report_ir.py .................................           [ 64%]
tests/integration/test_section_generation.py .........                   [ 82%]
tests/integration/test_section_repair.py .........                       [100%]
51 passed in 1.45s
```

## Full-suite and static verification

### Final full suite

```text
python -m pytest
555 passed in 70.49s
```

### Compilation

```text
python -m compileall -q project_report tests
```

Result: exit code 0 with no compilation errors.

### Schema closure check

An explicit Python check loaded all five static section schemas and verified that each schema's `properties` and `required` sets exactly equal its runtime model fields. It also verified `additionalProperties: false` for `ReportIR`, `TeamComposition`, and nested `TeamMember`.

Result:

```text
schema closure: 5 section schemas + ReportIR + TeamComposition + TeamMember
```

### Diff validation

```text
git diff --check
```

Result: exit code 0 with no whitespace errors.

## Independent review

- The first review found one Critical and five Important latent contract issues, primarily incomplete replacement validation, numeric substring matching, organization false positives/negatives, dropped background strategy data, open reused team schemas, and a hash guard that ended before parsing.
- Regression tests were added before fixes for every Critical and Important issue.
- The second review found no Critical issues and three remaining Important bypasses: report-level repair errors, broad organization suffix matching, and an untyped direct goal-strategy path.
- Regression tests were again added before fixes.
- Final re-review result: **Approved**, with no remaining Critical or Important findings. The reviewer independently confirmed the final focused suite at 51 passed and directly probed the repaired organization, quantification, repair, and dual-strategy behaviors.

## Self-review

### Schema closure

- Every new report model is frozen and forbids extra fields.
- The five static response schemas are top-level closed; nested structured tables are also closed.
- Required fields exactly match the runtime model field sets.
- Reused `TeamComposition` and `TeamMember` now reject extras, closing the entire `ReportIR` tree rather than only the newly added nodes.
- A schema response is checked for missing required and undeclared fields before Pydantic validation, so defaults cannot silently weaken the static model-output contract.

### Error-code determinism

- Validation issues use uppercase machine-readable codes.
- Issues are deduplicated by `(code, section_id)` and sorted by that stable key.
- `error_codes` is a sorted unique tuple, independent of traversal order or repeated occurrences.
- Focused tests assert the exact `("CHINESE_FORBIDDEN", "DATE_FORBIDDEN")` ordering for duplicated violations.

### Date and Chinese false-positive risks

- Bare month words are not rejected universally. Month detection requires temporal context or a day/year, preventing common component/name false positives such as `May controller` and `June valve`.
- Standalone `Q1` through `Q4` are rejected as forbidden quarter references.
- `spring mechanism` is not treated as a season/timeline reference.
- CJK detection is intentionally character-range based and does not reject Latin accents in names. It covers common and supplementary Chinese ideographs plus ideographic zero.
- Remaining date-language ambiguity is handled conservatively: temporal prepositions such as `in June` are rejected because the global policy forbids month-only dates.

### Exact word-target tolerance

- The tolerance is exactly five percent, matching `assets/prompts/common/word-budget.md`.
- Lower and upper bounds are inclusive integers computed with ceiling/floor, so target 100 accepts 95 through 105 and rejects 94/106.
- All budgeted semantic body content is counted, including modules, goals, outcomes, numbered items, tables, and visible team rows.
- Titles, headings, organization metadata, role-required flags, and fact IDs do not inflate the allocated body count.

### Repair isolation

- The JSON user payload is asserted to contain exactly six authorized keys.
- The repair prompt is composed through the common composer and frozen `ComposedPrompt` contract, using an immutable versioned repair registry.
- Unrelated hashes are snapshotted before prompt/model work and compared in a `finally` block spanning invocation, parsing, schema validation, Pydantic validation, fact checks, content validation, and return.
- The replacement must be the same complete typed section, use only allowed fact IDs, preserve the supplied strategy externally, satisfy table/numbering and word-target constraints, and pass visible-text validation.
- Quantification repair is verifiable without unauthorized fact statements by requiring removal of quantitative tokens when `QUANTIFICATION_NOT_ALLOWED` is supplied.
- Report-level errors that cannot be verified from the restricted repair inputs, such as `ORGANIZATION_NAME_CHANGED`, are rejected before model invocation instead of being falsely reported as repaired.

## Files changed

- `project_report/report/__init__.py`
- `project_report/report/models.py`
- `project_report/report/generate.py`
- `project_report/report/word_count.py`
- `project_report/report/validate.py`
- `project_report/report/repair.py`
- `project_report/report/json_schema.py`
- `project_report/prompts/composer.py`
- `project_report/prompts/__init__.py`
- `project_report/team/build.py`
- `assets/prompts/schemas/title-summary.schema.json`
- `assets/prompts/schemas/background-goals.schema.json`
- `assets/prompts/schemas/technical-solution.schema.json`
- `assets/prompts/schemas/outcomes-impact.schema.json`
- `assets/prompts/schemas/conclusion.schema.json`
- `assets/prompts/tasks/background-goals.md`
- `assets/prompts/repair/section.md`
- `tests/unit/test_report_ir.py`
- `tests/integration/test_section_generation.py`
- `tests/integration/test_section_repair.py`

## Concerns

- Exact organization enforcement is necessarily conservative without a general named-entity model. Structural organization fields are locked exactly; visible text detects same-prefix renames and strong explicit legal-entity additions while deliberately avoiding broad suffix heuristics that caused technical false positives.
- The restricted repair contract cannot verify report-level errors whose necessary frozen context is intentionally excluded. Those codes fail closed before model invocation and must be repaired by a higher-level operation that can supply an authorized validator context.
- No Task 9+ style selection, Typst rendering, page layout, PDF generation, or end-to-end orchestration was added.

## Final-package review hardening after commit 0debb20

### Scope and supersession

This final-package review remained entirely inside Task 8. It added no Task 9 style selection, Typst, rendering, layout, PDF, or orchestration work.

The JSON Schema statements in the earlier controller snapshot are superseded by this section. Runtime and schema validation now use jsonschema's Draft202012Validator for the project's explicitly supported, fail-closed schema subset, declared directly in pyproject.toml as jsonschema>=4.25,<5. The verification environment used jsonschema 4.25.1. Unknown keywords, non-local references, and valid Draft vocabularies outside the project subset remain intentionally rejected.

The project-specific recursive prevalidation layer still rejects unknown keywords, limits references to resolvable local JSON Pointers, and visits every nested schema branch before instance validation.

### Final-package RED/GREEN evidence

Every production correction below was preceded by a minimal failing regression and an observed expected failure.

1. Latin-script non-English text and repair routing:
   - RED: French, Spanish, and German sentences produced no error; NON_ENGLISH_TEXT_FORBIDDEN and NON_ENGLISH_SCRIPT_FORBIDDEN were rejected by targeted repair before model invocation.
   - GREEN: normalized deterministic lexical scoring rejects clearly dominant French/Spanish/German marker sets as NON_ENGLISH_TEXT_FORBIDDEN; English prose containing José García remains accepted. Both language codes are section-local repair codes and replacement content is rerun through the authoritative section validator.
   - Focused result: 6 passed.
2. Additional no-time bypasses:
   - RED: Monday, 3 PM, 08:30, two hours, 30 minutes, for a week, every week, long-term, at present, FY25, 1990s, and coming months all escaped; an unchanged Monday repair was accepted.
   - GREEN: weekday, clock, fiscal-period, decade, duration, recurrence, and relative-period grammar now produces DATE_FORBIDDEN. May controller, June valve, and spring mechanism remain allowed, and unchanged temporal repair fails.
   - Focused result: 16 passed.
3. Additional source artifacts:
   - RED: According to a study, Prior research, manuscript, preprint, thesis, Published in Nature, Volume 12 Issue 3, Volume 12, Issue 3, compact E=mc², and authoritative author surname Doe escaped; unchanged repair also passed.
   - GREEN: direct source/publication/formula patterns cover those forms, including optional volume/issue punctuation; prohibited author metadata derives a bounded surname fragment, and repair reruns the same visible-text checks.
   - Focused result: 11 passed.
4. Bare additional organizations:
   - RED: Google, Acme, and IBM Research in organization-action contexts were accepted when the primary organization was Northbridge Systems.
   - Final self-review RED: a valid TeamComposition with role_required false and member role None reached string tokenization and raised TypeError.
   - GREEN: contextual capitalized-entity extraction now uses an explicit allowlist derived from the existing primary organization, document/section titles, team names and present roles, modules, and table headers, plus the existing bounded technical-entity/acronym rules. The three external entities are rejected while team names, optional roles, the exact primary organization, structural entities, and technical phrases remain accepted.
   - Focused result: 29 passed.
5. Quantity completeness and canonical equality:
   - RED: $12 and €12 collapsed to bare 12; 3:1 and 3–5 ms split; twelve percent, a dozen, and third were not scanned.
   - GREEN: one canonical scanner preserves currency prefixes, treats ratios/ranges as single tokens, normalizes word cardinals and ordinals, maps a dozen to 12, and keeps these tokens under the same frozen quantitative allowlist. All previously approved scientific notation, compound units, signs, fractions, and locale-grouped numbers remain supported.
   - Focused result: 22 passed.
6. Frozen-hash acquisition order:
   - RED: a side-effectful Sequence mutated unrelated hashes while validation_errors was read before the baseline snapshot, so repair completed without detecting the change.
   - GREEN: the stable snapshot is acquired before validation-error or other caller-controlled collection reads; requested-code derivation is inside the guarded try/finally; an additional pre-model comparison prevents invocation after payload-side mutation; the final comparison continues to cover response parsing and validation.
   - Focused result: 4 passed.
7. Draft 2020-12 equality and schema prevalidation:
   - RED: True satisfied a numeric const of 1, [1, 1.0] passed uniqueItems, and an invalid patternProperties regex was accepted.
   - GREEN: Draft202012Validator.check_schema and instance validation provide library-standard boolean/numeric equality, JSON numeric uniqueness, and regex/schema validation for the supported project subset. The public JSONSchemaValidationError interface and established missing-field/size messages remain stable.
   - Full section-generation result: 20 passed.
8. Consolidated Task 8 behavior:
   - The complete focused suite covers all eight final-package findings plus every previously approved Task 8 contract.
   - Result: 211 passed in 1.69s.

### Final-package verification

Focused Task 8 command:

    python -m pytest tests/unit/test_report_ir.py tests/integration/test_section_generation.py tests/integration/test_section_repair.py -v
    211 passed in 1.69s

Full repository command:

    python -m pytest
    715 passed in 39.95s

Compilation and diff commands:

    python -m compileall -q project_report tests
    git diff --check

Both exited 0. Git emitted only the repository's existing LF-to-CRLF working-copy notices; no whitespace errors were reported.

Schema/runtime closure result:

    schema closure: 5 static/runtime pairs + representative Draft 2020-12 payloads + ReportIR/TeamComposition/TeamMember(role=None)

The closure script verified exact properties/required equality for all five static section schemas, additionalProperties false, representative payload validation through the new Draft 2020-12 path, and closed ReportIR, TeamComposition, and nested TeamMember schemas.

### Final-package concerns

- Latin-language detection is deliberately deterministic and bounded to high-signal English/French/Spanish/German lexical evidence; it is not a general NLP language detector. The threshold prevents accented person names alone from causing rejection.
- Organization detection remains a deterministic contextual entity contract rather than general named-entity recognition. It fails closed for unallowlisted organization-like candidates in the covered organizational contexts while preserving explicit structural and technical allowlists.
- Word-number scanning intentionally treats spelled cardinal/ordinal quantities as quantitative claims subject to frozen allowlist support.
- Targeted repair still rejects report-level errors whose required context is intentionally absent from the exact six-key repair payload.
- A global pip check reports two pre-existing environment conflicts outside this project's dependencies: mcp-server-fetch requires an older httpx, and pyinstaller excludes the installed pefile version. Project tests, compilation, schema closure, and diff validation are unaffected.
- No Task 9 work was introduced.

## Authoritative final Task 8 decision and verification after `7879d3c`

### Scope and supersession

This section is the authoritative final record for Task 8 and supersedes every earlier statement that allowed a one-to-three-token foreign-language tolerance. Task 9 remained forbidden throughout this hardening pass: no style selection, Typst, layout, rendering, PDF generation, or orchestration behavior was added.

The final language contract is strict English for every generated visible field and line. Foreign prose is rejected even when it is short, including the binding examples `Résumé technique.` and `Validación robusta.`. Language classification is field-local/line-local and never uses whole-report concatenation to let unrelated English prose dilute a foreign field or to let an organization name contaminate another field's classification.

Only exact frozen original entities are exempted from language/script classification:

- the exact user name and exact team-member full names;
- the exact primary organization;
- explicit model/code identifiers;
- industry-standard acronyms;
- mathematical and technical symbols.

The exemption is language-only. The original visible text still passes through the authoritative no-time, source-artifact, organization, fact-ID, quantity, strategy, and word-budget checks. Non-Latin writing scripts remain strictly rejected unless the characters are inside an exact frozen original entity.

### Final RED/GREEN root causes

Every production behavior change in this final pass had a failing regression first and was rerun GREEN after one root-cause correction.

1. Strict per-field English validation:
   - RED: Italian, Portuguese, Dutch, Polish, Romanian, Turkish, mixed Spanish/English prose, and short fields such as `Résumé technique.`, `Validación robusta.`, and `Projet technique fiable.` escaped or were classified only after whole-report concatenation. Exact frozen names such as `José García` and organizations such as `Société Générale` also needed an explicit exemption boundary.
   - GREEN: visible text is classified per field/line with the complete offline langid language model. Four-token windows detect mixed-language spans; short foreign fields use the strict short-field confidence boundary; exact frozen user/team/organization strings are removed only from the language view.
   - Final-gate regression root cause: the Unicode word regex used by the Latin-language path also accepted non-Latin letters, and an initial filter retained ideographic punctuation while stripping Romanian diacritics. The corrected classifier view preserves Latin letters and diacritics plus ASCII syntax, replaces non-Latin letters and non-ASCII punctuation, and leaves CJK/non-Latin rejection to the dedicated script validators. This restored stable error-code deduplication without weakening strict rejection.
   - Focused language result: 20 passed.
2. Recurrence and grammatical `will` ambiguity:
   - RED: `every other week`, `alternate weeks`, `fortnightly`, and `biannually` escaped; `Free will supports autonomous choice.` and `The legal will governs distribution.` were false positives.
   - GREEN: the recurrence grammar covers the new variants, while the future-modal pattern excludes the bounded noun phrases `free will` and `legal will`. Existing future-modal violations remain rejected.
   - Focused temporal result: 63 passed.
3. Contextual author/source detection:
   - RED: prohibited author `Ada Green` escaped in `Green explains/observes/notes/suggests/presents/shows ...`; the publication token `abstract` also rejected the ordinary technical sentence `The abstract interface isolates implementation details.`.
   - GREEN: surname detection now requires attribution structure (`Surname` plus a verb-like predicate, `according to Surname`, passive `...ed by Surname`, or et-al context), rather than a finite attribution-verb list. Publication `abstract` requires publication-like predicate context.
   - Focused source/author result: 27 passed.
4. Organization grammar and authority:
   - RED requirement cases: `Google advises the team.` and `The system integrates Google Cloud.` had to reject; `Artificial Intelligence supports automation.` and `Bayesian Optimization supports the method.` had to remain valid along with the established structural/team/technical controls.
   - Initial RED regression: broad subject/object grammar produced 12 failures and 12 passes in the 24-case organization group.
   - Root cause: the generic subject matcher interpreted the bare article in unchanged prose such as `The bounded architecture ...` as an organization because `bounded` ends in `ed`. Article-prefixed technical entities were also checked with the article still attached.
   - GREEN: bare sentence articles are never organization candidates; article-prefixed technical entities are evaluated on their semantic tokens. The desired `Google` subject and `Google Cloud` object candidates remain rejected, exact frozen team/organization entities remain allowed, and generated titles/modules/headers still cannot authorize themselves.
   - Focused organization result: 24 passed.
5. Quantity inflections, fractions, and distinct cardinals:
   - RED: `doubled`, `doubling`, `twice`, and `half percent` were not scanned; `twelve and thirteen sensors` collapsed into the unsupported synthetic value `25 sensors`; `one hundred and five sensors` had to remain one compound quantity. The new scanner/report group produced 7 failures and 1 pass before implementation.
   - Root causes: the cardinal grammar permitted `and` between arbitrary simple cardinals, and after the grammar split the generic unit branch consumed `and` as a unit, producing `12 and`.
   - GREEN: multiplier inflections canonicalize to `2x`; `half percent` canonicalizes to `0.5 percent`; `and` joins a number only when the prefix contains `hundred`, `thousand`, or `million`; and the reserved conjunction cannot be consumed as a generic unit. `twelve and thirteen sensors` yields the exact tokens `12` and `13 sensors`, while `one hundred and five sensors` yields `105 sensors`.
   - Report-level authorization proves that a combined `25 sensors` frozen claim cannot authorize the two distinct quantities, while the two exact canonical tokens can.
   - Focused quantity result: 8 passed.

### Direct dependency decision and tradeoffs

The project directly declares:

    jsonschema>=4.25,<5
    langid>=1.1.6,<2

The final environment used `jsonschema 4.25.1` and `langid 1.1.6`.

- `jsonschema` supplies Draft 2020-12 meta-schema and instance semantics for the project's documented fail-closed subset. The project prevalidator continues to reject unknown keywords, unresolved/non-local references, and unsupported vocabulary instead of silently accepting them.
- `langid` is offline and deterministic for its pinned model/version range; it does not send report content to a network service. Statistical language identification remains inherently probabilistic for isolated ambiguous tokens, so exact frozen-entity exemptions and bounded technical-English controls are explicit and regression-covered rather than inferred from generated output.

### Minor disposition

- The prior short-author-surname homonym Minor remains fixed by contextual attribution structure rather than a global surname fragment ban.
- The temporary one-to-three-token foreign-language tolerance is rejected and superseded by the strict-English rule in this section.
- The final mixed-script duplicate-code issue was fixed rather than deferred: non-Latin scripts are rejected by their dedicated stable codes, and only the Latin view reaches the Latin-language classifier.
- No style, Typst, rendering, layout, PDF, or Task 9 concern was accepted into Task 8 scope.

### Final verification evidence

Focused Task 8 command:

    python -m pytest tests/unit/test_report_ir.py tests/integration/test_section_generation.py tests/integration/test_section_repair.py -q

Result: 302 collected tests, exit code 0.

Full repository command:

    python -m pytest

Result: 806 passed in 65.23 seconds.

Static and diff commands:

    python -m compileall -q project_report tests
    git diff --check

Both exited 0. Git reported only the repository's LF-to-CRLF working-copy notices; no whitespace errors were reported.

The explicit dependency/schema/runtime closure check reported:

    dependencies: jsonschema=4.25.1; langid=1.1.6
    schema closure: 5 static/runtime pairs + project Draft-2020-12 subset payload + ReportIR/TeamComposition/TeamMember(role=None)

It verified exact static `properties`/`required` equality with the five runtime section models, `additionalProperties: false`, a representative supported Draft-2020-12 payload through the authoritative validator, and closed `ReportIR`, `TeamComposition`, and nested `TeamMember` behavior with an optional role.

### Final concerns

- Offline language identification is statistical, but the binding short/long/mixed-language examples, per-field isolation, exact frozen-entity exemptions, non-Latin script handling, technical English controls, and stable error-code behavior are all regression-covered.
- Organization extraction is a bounded deterministic entity policy rather than a general named-entity recognizer. The contract deliberately combines exact frozen authority, contextual subject/object/relationship structures, and explicit technical concepts.
- The restricted targeted-repair API continues to fail closed for report-level errors whose frozen context is intentionally absent from the exact six-key payload.
- No Task 9 work was introduced.

## Controller review hardening after `ed99214`

### Reopened status

The controller-side review reopened Task 8 after the initial commit. Every requested finding was handled with an isolated failing regression before its production change. No Task 9 work was started.

### Additional RED/GREEN evidence

The reopened TDD cycles covered these controller findings and subsequent exact reviewer probes:

1. Full supplied-schema conformance:
   - RED: generation accepted `document_title: null`; repair accepted nested `minLength` violations; runtime executive summaries accepted a missing/null title.
   - GREEN: `ExecutiveSummarySection.document_title` is required and nonempty; a stdlib recursive Draft-2020 validator now handles the project's assertion/applicator subset, prevalidates the complete schema graph including unused definitions/branches, supports boolean schemas, enforces `$ref` siblings and composition, and fails closed on unsupported or malformed keywords.
2. English-only visible text:
   - RED: Cyrillic, Hangul, kana, Arabic, and supplementary scripts were accepted.
   - GREEN: non-Latin writing scripts produce deterministic `NON_ENGLISH_SCRIPT_FORBIDDEN`; normal Latin accents, punctuation, symbols, degree notation, and the micro sign remain allowed; Chinese ideographs retain `CHINESE_FORBIDDEN` coverage.
3. No-time policy:
   - RED: standalone quarters, relative terms, updates, schedules, phase labels, chronology, seasons, numeric/spelled durations, frequency terms, future language, intervening-word phases, and immediate-time wording were accepted; unchanged repair outputs could pass.
   - GREEN: all controller/reviewer probes produce `DATE_FORBIDDEN`, including `Q1`, `tomorrow`, `currently`, `next/prior/first implementation phase`, `Phase A`, `later`, `updated/updates`, `then/in sequence/sequentially`, schedules, temporal seasons, `6-month`, `six-month`, `thirteen months`, `half a year`, `weekly/biweekly`, `soon/now/immediately`, and future language. Repair reruns the authoritative section validator.
4. Source artifacts:
   - RED: prohibited source fields were not automatically derived; normalized case/punctuation variants and broader author/study/conference/caption/figure/formula language escaped.
   - GREEN: all `TechnicalFacts.prohibited` fields are flattened automatically and matched with case-insensitive NFKC/token normalization; strengthened category patterns cover the requested attribution, citation, publication, formula, figure/table, and caption forms. Applicable repair checks rerun locally; report-level fragment errors remain fail-closed when their forbidden context is unavailable under the six-key repair contract.
5. Organization lock:
   - RED: institutes, labs, agencies, foundations, associations, plural entities, same-prefix extensions, acronym entities, possessive/appositive forms, and longer primary-name extensions escaped; broad suffix rules also rejected technical laboratory phrases.
   - GREEN: organization checking uses exact structural equality plus explicit same-prefix extension checks, curated singular/plural legal-entity forms, contextual acronym extraction, exact punctuation/possessive normalization, and a bounded technical-laboratory descriptor exception. Controller/reviewer positives such as `Eastlake Research Institute`, `Acme Labs`, `Regional Energy Agencies`, `The Open Science Foundation, ...`, `NASA’s ...`, `NASA, ...`, and `Northbridge Systems Europe` are rejected, while `Control Systems`, `Validation Group`, `Laboratory Systems`, and article/proper-name `Validation Laboratory` appositives remain accepted as technical phrases.
6. Quantitative boundaries:
   - RED: attached units/multipliers, scientific notation, exponent/compound units, vulgar/mixed fractions, Unicode signs, leading decimals, and repeated thousands groups were omitted, truncated, or split.
   - GREEN: one canonical whole-quantity scanner preserves complete value, sign, multiplier, fraction, grouping, and unit semantics. Covered forms include `12x`, `12ms`, `1e3 ms`, `12m²`, `12kg·m/s²`, `12×3`, `½ inch`, `−12 °C`, `.5 ms`, `1½ inch`, `1 1/2 inch`, `1,000,000 kg`, and `1.000.000 kg`. Allowlisting compares complete canonical tokens only.
7. Frozen-hash isolation:
   - RED: mutation during payload construction or response parsing could escape the original guard, and side-effectful snapshot mappings could mutate the baseline.
   - GREEN: snapshot acquisition fails closed unless given a plain dict or immutable mapping proxy, verifies stable double acquisition, and the `finally` guard spans payload creation, registry lookup, prompt composition, invocation, parsing, validation, return, and exception paths.
8. Exact word tolerance:
   - RED: float arithmetic lost precision for large targets.
   - GREEN: bounds use `(target * 95 + 99) // 100` and `target * 105 // 100`, preserving exact inclusive five-percent behavior at arbitrary integer sizes.

### Final controller-focused verification

```text
python -m pytest tests/unit/test_report_ir.py tests/integration/test_section_generation.py tests/integration/test_section_repair.py -v
```

Result:

```text
160 passed in 1.11s
```

### Final full-suite verification

```text
python -m pytest
664 passed in 42.57s
```

### Final static and closure verification

```text
python -m compileall -q project_report tests
git diff --check
```

Both commands exited 0. An explicit closure script confirmed exact static/runtime field equality for all five section schemas, recursively validated representative payloads, and reconfirmed `additionalProperties: false` for `ReportIR`, `TeamComposition`, and `TeamMember`.

### Final independent re-review

The final read-only re-review approved the stable snapshot with no remaining Critical or Important findings. It independently verified the last phase/immediacy, organization appositive/technical-laboratory, spaced mixed-fraction, locale-grouped quantity, recursive schema-prevalidation, boolean-schema, and previously approved controller behaviors.

### Final concerns

- The in-repository JSON Schema validator deliberately implements and prevalidates a documented Draft-2020 assertion/applicator subset sufficient for project schemas and supplied repair schemas. Unknown keywords fail closed instead of being silently ignored; no undeclared third-party dependency was added.
- Organization extraction remains a bounded deterministic entity contract rather than general-purpose NLP. Its exact allowlist, explicit entity forms, acronym context, and technical-laboratory exception are regression-covered for the controller's positive and negative cases.
- The restricted repair API still cannot verify report-level context that is intentionally absent from its exact six-key payload. Such errors are rejected before model invocation rather than falsely marked repaired.

## Final-package review conclusion

The immediately preceding controller-review section is retained as historical evidence for commit ed99214 and snapshot 0debb20. Its stdlib-only JSON Schema and no-new-dependency statements are superseded by the final-package review evidence above.

The delivered Task 8 state uses jsonschema>=4.25,<5 directly, passed the 211-test focused suite and 715-test full suite, passed compileall and diff validation, and passed the explicit five-schema/runtime closure check including TeamMember(role=None). All eight final-package Important findings have observed RED and GREEN evidence. No Task 9 work was introduced.

## Post-commit dual-review hardening after 56a167b

This section supersedes the earlier final-package counts and conclusions. A delayed read-only review of commit 56a167b found additional ambiguity, false-positive, and caller-side-effect edges. The controller then supplied broader variants. Every accepted production correction below was reproduced RED before implementation and rerun GREEN.

### 1. Generalized offline language identification

Root cause:

- The first Latin-language detector used small French/Spanish/German marker tables. Clear short sentences with few markers escaped, while English technical prose containing words such as die could be misclassified.

RED reproductions:

- Short French, Spanish, and German: Projet technique fiable; Validación técnica robusta; Technische Validierung funktioniert.
- Italian, Portuguese, Dutch, and Polish controller variants.
- English false positives: LA, CE, and EST validate signals; Die casting uses die tooling; die surfaces remain stable.

GREEN:

- Replaced the foreign marker tables with offline deterministic langid classification, declared directly as langid>=1.1.6,<2.
- The classifier is restricted to the relevant Latin-script language family and cached once per process.
- Strong English technical evidence prevents short-domain-text misclassification while the classifier supplies cross-language generalization.
- José García in English prose, uppercase abbreviations, die-casting prose, and prior English controls remain accepted.

Focused language result: 13 passed.

Tradeoff:

- langid is an offline statistical classifier, not a remote service. Short technical fragments can be ambiguous, so bounded English technical evidence remains a deliberate false-positive guard.

### 2. Temporal grammar ambiguity and expanded variants

Root cause:

- Bare past was treated as temporal even in spatial technical prose.
- Indefinite a/an durations allowed a second, conflating ordinal channel selection with a time duration.
- Noon/midnight, word clock times, recurrence variants, word fiscal periods/centuries, modal future wording, planned/recently, and short-term were absent.

RED reproductions:

- False positives: a second channel; propagates past the filter.
- Bypasses: noon, midnight, three o'clock, one and a half hours, twice per week, each week, per week, fiscal year twenty-five, twentieth century, will, planned, recently, and short-term.

GREEN:

- Spatial past is allowed; in the past remains temporal.
- a/an duration grammar excludes second while numeric/spelled seconds remain supported.
- The expanded clock, recurrence, fiscal-period, century, future, planning, recency, and term grammar produces DATE_FORBIDDEN.
- All prior listed bypasses and May controller, June valve, spring mechanism controls remain covered.

Focused temporal result: 44 original/ambiguity cases and 30 expanded-bypass/control cases passed.

### 3. Source artifacts and contextual author surnames

Root cause:

- Direct source patterns omitted common research/publication/equation variants.
- Derived surnames were inserted into the global prohibited-fragment set, so ordinary words such as green and May could collide with author names.

RED reproductions:

- According to research, A paper, Our study, Scholars reported, dissertation, abstract, Vol. 12 No. 3, F=ma, and y=mx+b.
- Ada Green versus A green indicator; Ada May versus The May controller.

GREEN:

- Direct attribution, publication metadata, and compact equation patterns cover the variants.
- Author surnames are no longer globally forbidden fragments. They trigger only in bounded citation/attribution contexts such as Doe describes, according to Doe, Doe et al., or reported by Doe.
- The existing authoritative Doe surname test remains rejected; Green/May ordinary prose remains accepted.

Focused source result: 21 passed.

Minor disposition:

- The delayed review's short-surname homonym Minor was fixed as part of this contextual author-reference change rather than deferred.

### 4. Organization entity authority boundaries

Root cause:

- The action-context verb set omitted collaborates, contributes, and publishes, and no partnership-with pattern existed.
- Generated titles, modules, and table headers were used as allowlist inputs, permitting output fields to authorize their own extra organization.
- Common technical concepts before supports/validates were treated as organizations.

RED reproductions:

- Google collaborates, Acme contributes, IBM Research publishes, and partnership with Google.
- Self-authorization through a generated module, section title, or table header named Google.
- Technical false positives: Machine Learning supports automation; Linear Regression supports the method.

GREEN:

- Added the organizational action/relationship contexts.
- The allowlist now derives only from the frozen primary organization and team identities/roles; generated narrative/structural fields cannot self-authorize.
- Exact curated technical concepts and existing technical-entity rules prevent the reviewed technical false positives.

Focused organization result: 20 passed.

### 5. Complete word/currency/multiplier quantity semantics

Root cause:

- Spelled quantities kept percentages but dropped other following units.
- Spelled ranges split into bare endpoints.
- Lexical ordinal compounds such as first-class were scanned.
- Currency codes, the rupee symbol, fractional phrases, and multiplier verbs were absent.

RED reproductions:

- twelve kg/meters, a dozen sensors, three to five ms, USD 12, ₹12, half a percent, doubles, and first-class validation.
- Bare 12 allowlist incorrectly authorized twelve kg, a dozen sensors, USD 12, and ₹12.

GREEN:

- Spelled cardinal/dozen quantities retain following units/nouns.
- Spelled ranges canonicalize as one range token.
- Currency codes and symbols remain attached; half a percent canonicalizes to 0.5 percent; doubles/triples canonicalize to multiplier tokens.
- Hyphenated lexical compounds are excluded, while genuine ordinals remain available as quantitative tokens.
- Bare-number authorization no longer grants units, currencies, ranges, or multipliers.

Focused quantity result: 24 prior/meaning cases and 22 expanded cases passed.

### 6. Frozen-hash snapshot before word-target behavior

Root cause:

- word_target validation compared word_target < 0 before acquiring the frozen baseline. An int subclass could overload comparison and mutate unrelated hashes before the snapshot.

RED reproduction:

- MutatingWordTarget changed the team hash during __lt__; repair completed and accepted the changed baseline.

GREEN:

- The stable unrelated-hash snapshot is now the first operation in repair_section.
- word-target type/range validation, validation-error iteration, every other caller-controlled collection read, prompt/model work, parsing, validation, and all exits remain inside the guarded try/finally.
- A pre-model comparison continues to prevent invocation after payload-side mutation.

Focused hash result: 3 critical ordering paths passed, with the complete repair integration suite included below.

### 7. Accurate JSON Schema subset contract

Review evaluation:

- Full Draft 2020-12 vocabulary support was not an approved requirement. The explicit architecture requires project unknown-keyword fail-closed behavior and local JSON Pointer references.
- Therefore unevaluatedProperties and local-anchor reference acceptance were not added.

Documentation correction:

- The public docstring and report now describe a fail-closed project Draft-2020-12 subset implemented with Draft202012Validator semantics.
- They no longer claim full Draft vocabulary/reference compatibility.
- jsonschema>=4.25,<5 remains a direct dependency and provides the required const, enum, uniqueItems, meta-schema, regex, and supported-keyword semantics.

### Final post-review verification

Focused Task 8:

    python -m pytest tests/unit/test_report_ir.py tests/integration/test_section_generation.py tests/integration/test_section_repair.py -v
    271 passed in 4.23s

Full repository:

    python -m pytest
    775 passed in 42.90s

Static and closure:

    python -m compileall -q project_report tests
    git diff --check

Both exited 0. The explicit closure script reported:

    dependencies: jsonschema=4.25.1; langid=1.1.6
    schema closure: 5 static/runtime pairs + project Draft-2020-12 subset payloads + ReportIR/TeamComposition/TeamMember(role=None)

### Post-review concerns

- Offline language identification is deterministic for a fixed langid model/version but remains probabilistic classification. The regression set covers eight Latin-script languages plus technical English ambiguity, abbreviations, and accented names.
- Organization detection remains a bounded deterministic entity policy rather than general NER. Output fields cannot self-authorize; reviewed technical concepts are explicitly distinguished.
- The schema API intentionally accepts only the documented project subset. Unsupported but otherwise valid Draft vocabularies fail closed by design.
- The global Python environment still has unrelated pip-check conflicts for mcp-server-fetch/httpx and pyinstaller/pefile; project tests, compilation, closure, and dependency imports pass.
- No Task 9 work was introduced.

## Final authoritative closure

The detailed **Authoritative final Task 8 decision and verification after `7879d3c`** section above, together with this closure, supersedes every intervening historical count, conclusion, and temporary short-language tolerance in this report. The delivered final state is strict English per generated visible field/line with only exact frozen original entities/code/acronyms/symbols exempted; it passed the 302-test focused Task 8 suite, the 806-test repository suite, compileall, dependency/schema/runtime closure, and diff validation. No Task 9 work was introduced.
