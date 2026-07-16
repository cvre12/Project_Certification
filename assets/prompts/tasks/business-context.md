# Business context extraction

Classify the user's organization for report planning without changing the
organization name. Reproduce the organization string verbatim in structured
output.

Return:

- `organization`: the exact organization string from user input.
- `organization_kind`: `academic` for universities, colleges, institutes,
  labs, and research centers; otherwise `corporate`.
- `domain`: a concise English description of the likely business or research
  domain.
- `role_required`: `false` for academic organizations and `true` for corporate
  organizations.

Do not expose `role_required` as report prose. It is an internal planning flag.
