# Input Contract

## Seven Inputs

| User label | `ReportRequest` field | Contract |
|---|---|---|
| Name | `name` | Required nonblank English/Latin-script identity text. |
| Company/Organization | `organization` | Required nonblank English/Latin-script identity text; this exact value is the only report organization. |
| Position | `position` | Required nonblank English/Latin-script identity text. |
| Work content | `work_content` | Required nonblank text. The generated report remains English only. |
| 论文PDF | `pdf_path` | Exactly one existing file whose suffix is `.pdf`, case-insensitive. |
| 位序 | `team_position` | Positive integer; Boolean values are invalid. |
| 字数 | `total_words` | Positive integer; Boolean values are invalid. |

`output_language` is frozen to `English`; it is not an eighth user choice.
Do not accept multiple papers, alternate output languages, style selection,
dates, or extra organization fields as additional run inputs.

## Request JSON

The CLI consumes one JSON object matching `ReportRequest`:

```json
{
  "name": "Morgan Reed",
  "organization": "Northbridge Systems",
  "position": "Project Lead",
  "work_content": "Coordinates validation activities.",
  "team_position": 1,
  "total_words": 1200,
  "pdf_path": "C:/reports/paper.pdf",
  "output_language": "English"
}
```

Use forward slashes inside JSON paths when practical. Preserve user-provided
identity spellings exactly after validation. Do not infer missing values from
the paper.

## Validation Ownership

The service integration must use the repository input validator and the
workflow must call its configured `validate_input` service before freezing the
word budget or doing model work. Pydantic parsing in `scripts/run_report.py`
does not authorize bypassing the stricter identity, file-count, or file-existence
checks in `project_report/input/validate.py`.

Stop immediately on invalid input and report the field plus the required form.
Do not create a run directory, reserve names, or invoke a model after an input
failure.

