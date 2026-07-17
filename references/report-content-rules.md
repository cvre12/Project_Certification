# Report Content Rules

## Final Narrative Contract

Every visible report section must satisfy all of these rules simultaneously:

- English only.
- No first-person, second-person, or third-person personal, possessive, or
  reflexive pronouns: all person pronouns are forbidden.
- No dates or times, including years, months, quarters, seasons, durations,
  schedules, relative-time phrases, timelines, or phase labels implying time.
- The exact Company/Organization input is the only organization; do not add a
  parent, affiliate, customer, vendor, market body, or paper organization.
- Use only frozen input facts and approved paper-derived facts. Preserve the
  meaning and context of every supported quantity.
- No source metadata, citations, paper attribution, patent attribution,
  formulas, equations, or reproduced figure/table material.
- No invented people, geographies, currencies, amounts, products, customers,
  certifications, benchmarks, comparisons, performance claims, or causal claims.
- Meet each frozen section word budget within the repository tolerance through
  relevant detail, never padding or repetition.
- Return schema-conforming section objects during model stages; never mix report
  prose with layout or styling instructions.

## Agent-Facing XML Rules

Every agent-facing prompt must express project rules in XML. Include a single
root element and explicit child elements for the applicable authority and output
contract. A valid dispatch shape is:

```xml
<project_report_task>
  <authority>Python-validated frozen inputs and fact IDs only.</authority>
  <language>English only.</language>
  <pronouns>Forbid all person pronouns.</pronouns>
  <dates_and_times>Forbid all date-like and time-like content.</dates_and_times>
  <organization>Use only the exact primary organization.</organization>
  <source_boundary>Forbid source metadata and patent attribution.</source_boundary>
  <schema>Return exactly one object matching the supplied schema.</schema>
  <task_payload><!-- only the minimum task-local payload --></task_payload>
</project_report_task>
```

Do not weaken a rule because a downstream model or upstream Humanizer convention
conflicts with it. The project XML policy has priority.

## Humanizer Candidate Loop

Humanizer applies only to English prose that will appear as final-report
narrative during creation, rewriting, repair, or review. Do not route Python,
Typst, JSON keys, schema IDs, fact IDs, hashes, paths, or control fields through
Humanizer.

If Humanizer is used by configured runtime services:

1. Supply one complete section object plus frozen schema and authority.
2. Require one complete replacement object without wrappers or commentary.
3. Treat the result as a candidate.
4. Revalidate language, all person pronouns, dates and times, organizations,
   quantities and units, facts and fact IDs, and full schema.
5. Reject or repair a failed candidate. Only Python may freeze a passing result.

Humanizer must preserve headings, section order, paragraph/list structure,
content boundaries, authorized names, organization spelling, quantities, units,
identifiers, and fact IDs. Do not add personality, opinions, humor, anecdotes,
examples, uncertainty, or rhetorical asides. This Skill does not add a separate
Humanizer runtime call or an independent LLM17 call.

## Current Wiring Status

The repository now ships a built-in default service factory through
`project_report.workflow.runtime:create_services`, and the CLI uses it when no
override is supplied. That packaged runtime still requires explicit
environment-backed model-client factories, especially the section-generation
client and, when separate, the paper-distillation client.

Document the boundary honestly:

- a default workflow service factory exists;
- OCR fallback is still not wired into the packaged runtime;
- missing model-client factories are configuration errors, not a reason to
  invent fallback services; and
- Humanizer remains optional and candidate-only even when configured.
