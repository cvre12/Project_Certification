# Paper Use Policy

## Allowed Authority

The paper is evidence for technical content, not a source to cite or identify.
Only Python-validated, frozen, approved technical facts and technical terms may
enter report generation. Model extraction results remain candidates until
schema, chunk identity, page provenance, prohibited metadata, and deterministic
merge checks pass.

Permitted report support is limited to:

- approved technical fact statements associated with frozen fact IDs;
- approved technical terms after prohibited-organization filtering; and
- source-page provenance retained internally for validation and audit.

Source pages and internal fact IDs do not appear as citations in final narrative.

## Prohibited Final Content

Do not expose, quote, paraphrase, summarize, attribute, or infer:

- paper titles, authors, affiliations, DOI values, venues, publication details,
  references, or citations;
- dates, years, schedules, chronology, or other source time metadata;
- patents, intellectual-property identifiers, or patent attribution;
- formulas, equations, figure/table content, or captions; or
- organizations found only in the paper.

The exact Company/Organization input is the only organization authorized for
the report. A paper organization is captured as prohibited metadata and omitted.

## Chunk-Scoped Model Calls

Python cleans and chunks page-aware text. Each paper-distillation agent or model
call receives exactly one paper chunk with:

- one `chunk_id` and `chunk_index`;
- only the source pages and text belonging to that chunk;
- the paper-distillation XML rules; and
- the closed response schema.

Do not supply the full paper, a second chunk, the request identity, business or
team context, report sections, style registry, Typst source, HTML, or CSS.
Candidate results are written for audit, then Python reconstructs expected chunk
identity and freezes the deterministic union only when every candidate passes.

## Current Runtime Boundary

OCR is not currently wired into the packaged runtime. Do not claim automatic
OCR fallback. If configured extraction cannot obtain usable page text, request
a text-extractable PDF or report that later OCR service wiring is required.

The packaged CLI now defaults to the built-in runtime service factory, but
paper-model client construction and credentials still belong in explicit
environment-backed factories. The Skill must not fabricate or silently
substitute missing extraction or model services.
