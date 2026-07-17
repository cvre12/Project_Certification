# Style Migration Map

## Authority and Selection

The checked-in `assets/style/registry.json` is the generated, typed style
registry used by Python. `project_report/style/migrate.py` can regenerate that
asset from the extracted read-only Dify style oracle for migration verification;
normal report generation does not execute or mutate the source oracle.

Python selects a deterministic `StyleSelection` from the frozen registry and a
task-local style seed. The selection is frozen before Typst source generation.
Model output does not select, edit, or override style tokens.

## Source-to-Typst Mapping

| Frozen style family | Python/asset authority | Typst implementation |
|---|---|---|
| Skeleton profile | `style.models`, `style.selector`, `assets/style/registry.json` | `assets/typst/skeletons/*.typ` |
| Page, color, typography | Registry palette/rhythm/typography fields | `assets/typst/base/*.typ` |
| Cover layout | `cover_layout` | `assets/typst/covers/layouts.typ` |
| Title system, surface, decoration, accent, subtitle, container | Frozen title fields and compatibility maps | `assets/typst/titles/*.typ` |
| Section opening, shell, divider | Frozen section fields | `assets/typst/sections/*.typ` |
| Summary, lists, tables, team table | Frozen content-treatment fields | `assets/typst/content/*.typ` |
| Restrained geometry and placement | Frozen compatible motif fields | `assets/typst/geometry/motifs.typ` |

`project_report/style/assembler.py`, the skeleton router, and Typst builder
translate the frozen selection into task-local source. Rendering stays in Typst;
there is no HTML or CSS rendering path.

## Repair Invariants

A compile or validation failure may repair only the responsible task-local
Typst component or serialization defect. During every attempt:

- keep the frozen style JSON and its hash unchanged;
- keep the selected skeleton unchanged;
- keep report content, writing strategy, facts, input, and manifest unchanged;
- inspect local structured diagnostics rather than loading the entire registry
  or all Typst components into the coordinator context;
- rerun compilation and PDF validation after each bounded repair; and
- publish no PDF unless validation passes and workflow state reaches completed.

Never make a failing combination pass by choosing a different style, replacing
the skeleton, deleting a token, weakening a validator, changing column mode, or
adding a fallback skeleton. A permanent failure produces a concise actionable
error and no damaged PDF.

## Migration Versus Normal Runtime

Migration/parity tests may compare the extracted Dify oracle, generated registry,
fixed-seed selections, and Typst behavior. Those are development activities.
Normal report generation consumes the checked-in registry and requires neither
the migration source nor Git operations except where the configured preflight
still explicitly verifies a read-only source path for the current deployment.

