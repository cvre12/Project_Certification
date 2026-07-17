---
name: project-report-pdf
description: >
  Use when a user asks Codex to generate one English project-report PDF from a
  name, organization, position, work description, one paper PDF, team order,
  and word count. Do not use for arbitrary PDF conversion, OCR-only work,
  editing an existing report, or HTML/CSS document generation.
---

# Project Report PDF

## Core Contract

Act as a thin coordinator around the repository's deterministic Python workflow.
Python is the freezing authority: model or Humanizer output is only a candidate,
and only Python may validate, freeze, publish artifacts, advance workflow state,
or release the final PDF. Rendering is Typst only; do not introduce HTML or CSS.

Read all four references before a run:

- `references/input-contract.md`
- `references/paper-use-policy.md`
- `references/report-content-rules.md`
- `references/style-migration-map.md`

## Required Inputs

Collect exactly these seven user inputs:

1. **Name**
2. **Company/Organization**
3. **Position**
4. **Work content**
5. **论文PDF** — exactly one PDF
6. **位序** — a positive integer
7. **字数** — a positive integer

Validate the seven inputs using the rules in `references/input-contract.md`.
Do not invent a missing value or add a workflow choice. English only applies to
the final report narrative; the identity fields have the stricter validation
described in the input contract.

## Execution Workflow

Follow this order without skipping or reordering stages:

1. **Validate.** Validate the seven inputs and create one `ReportRequest` JSON
   object. Stop on the first invalid or missing value.
2. **Preflight.** Run preflight before model work:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\check_environment.ps1
   ```

   If preflight fails, show only the relevant install and verification commands.
   The Skill does not auto-install system software.
3. **Run Python.** Invoke the configured Python workflow; do not reproduce its
   orchestration in the agent context:

   ```powershell
   .\.venv\Scripts\python.exe scripts\run_report.py --request-json <request.json>
   ```

   `scripts/run_report.py` now defaults to the built-in factory
   `project_report.workflow.runtime:create_services`. A custom
   `--service-factory module:function` or `PROJECT_REPORT_SERVICE_FACTORY` still
   overrides it when needed.

   The packaged default runtime still requires explicit model-client wiring
   through environment-backed factories, especially
   `PROJECT_REPORT_SECTION_MODEL_FACTORY` and, when different,
   `PROJECT_REPORT_PAPER_MODEL_FACTORY`. OCR is not currently wired; do not
   claim automatic OCR fallback.
4. **Inspect local diagnostics only when needed.** On a recoverable Typst failure,
   inspect the shortest task-local diagnostic that identifies the failing
   component. Keep all frozen input, facts, report content, writing strategy,
   style, and state unchanged.
5. **Repair in place.** Repair the failing Typst component within the preserved
   task-local state. Never replace the selected style or skeleton during repair.
   Recompile and rerun the Python-owned PDF validators.
6. **Deliver.** A successful CLI run prints one PDF path. Confirm the workflow
   state is completed and deliver only the final PDF. Do not deliver JSON,
   Typst, logs, diagnostics, manifests, or intermediate assets.

On permanent failure, deliver no damaged or unvalidated PDF. Return a concise actionable error
with the failed stage, the stable error or diagnostic code when available, and
the next user action.

## Agent and Humanizer Boundary

All agent-facing prompts must use XML for the project rules and must carry the
applicable language, pronoun, date/time, organization, fact, schema, and output
constraints. A paper-distillation subagent receives exactly one paper chunk,
its chunk identity and source pages, the response schema, and no report, team,
style, Typst, HTML, CSS, or other paper chunks.

Final narrative is English only and forbids all person pronouns, dates or times,
additional organizations, source metadata, and patent attribution. Humanizer output is a candidate,
never final authority. Always revalidate language, pronouns,
dates and times, organizations, quantities, facts and fact IDs, and schema before
Python may freeze the replacement. Do not add an independent Humanizer or LLM17
runtime call from this Skill.

## Environment Setup (Windows)

These commands are instructions for the user or environment owner. Do not run
the `winget` commands without an explicit installation request.

```powershell
winget install --id Python.Python.3.13 -e
winget install --id Typst.Typst -e
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
python --version
typst --version
```

Git is not required for normal report generation. Git is needed only for source
development, updates, or repository maintenance.

## Delivery Checklist

- [ ] Seven inputs validated; exactly one input paper PDF.
- [ ] Preflight passed before any model work.
- [ ] Python workflow, frozen authority, and task-local state were preserved.
- [ ] No HTML or CSS entered the rendering path.
- [ ] Any repair retained the selected style and skeleton.
- [ ] Manifest/workflow state reached `completed` after PDF validation.
- [ ] Success response contains one PDF and only the final PDF.

## Known Gotchas

- A CLI without an explicit `--service-factory` now uses the built-in runtime
  factory. Missing model-client factories are still real configuration errors;
  report the required environment variables instead of inventing services.
- An image-only paper is not permission to improvise OCR. Report that a
  text-extractable paper or later OCR wiring is required.
- A compile error is not permission to select an easier style or skeleton.
- Successful internal artifacts are audit data, not deliverables.
