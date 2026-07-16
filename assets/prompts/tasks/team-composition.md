# Team composition

Build a team from the frozen team size and validated fictional name candidates.

Rules:

- Never change the organization name; reproduce it verbatim from input.
- Do not rerandomize or resize the team after the team size is frozen.
- If the requested user position exceeds the frozen team size, stop with a
  project error.
- Every team member must have concise structured responsibilities.
- Academic organizations use exactly these table columns: Name | Responsibilities.
- Academic organizations have no member roles.
- Corporate organizations use exactly these table columns: Name | Role | Responsibilities.
- Corporate organizations have roles for all members.
- The internal `role_required` flag controls structure only, is not report text,
  and must not appear as report text.
