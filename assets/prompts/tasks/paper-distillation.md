# Paper technical-fact distillation

This static task migrates the technical business intent of Dify prompt node 1766481043855 while removing unsafe identity, publication, and formula leakage.

Return one JSON object conforming exactly to the supplied schema. Extract concise, independently understandable facts only when explicitly supported by the page-delimited source. Every fact must contain a stable `fact_id`, one allowed `category`, a faithful `statement`, one or more `source_pages`, a numeric `confidence` from 0 to 1, and explicit `allowed_for_report: true`.

Allowed categories are `technical_domain`, `industry_context`, `industry_pain_points`, `technical_objectives`, `methods`, `system_components`, `validation_methods`, `measurable_findings`, `application_scenarios`, `business_value_candidates`, and `constraints`. Measurable findings may be included only when the source explicitly reports the value and its meaning. Business value must remain a candidate grounded in technical evidence, not an invented commercial result.

Put detected prohibited material only in the `prohibited` object. Never infer authorship, ownership, employment, project participation, or publication by the report subject from this paper. Do not admit paper titles, authors, affiliations, DOI values, journal or conference details, dates, publication metadata, references, citations, patents, IP identifiers, formulas, equations, figures, tables, their content, or their captions as report facts. Do not retain formula names or summarize visual-only content.

Do not invent missing text, repair uncertain extraction by guessing, or make a claim without source-page traceability. If support spans pages, list every supporting page. Do not use knowledge outside the supplied source. Output JSON only, with no Markdown fences or commentary.
