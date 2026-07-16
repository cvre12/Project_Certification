## Task 5 Report

### Changed files

- `project_report/business/__init__.py`
- `project_report/business/context.py`
- `project_report/names/__init__.py`
- `project_report/names/models.py`
- `project_report/names/normalize.py`
- `project_report/names/repository.py`
- `project_report/names/similarity.py`
- `project_report/names/sqlite_repository.py`
- `project_report/team/__init__.py`
- `project_report/team/build.py`
- `project_report/errors.py`
- `assets/prompts/tasks/business-context.md`
- `assets/prompts/tasks/fictional-name-candidates.md`
- `assets/prompts/tasks/team-composition.md`
- `tests/unit/test_names.py`
- `tests/integration/test_name_repository.py`
- `tests/unit/test_team.py`

### RED evidence

Command:

```powershell
python -m pytest tests/unit/test_names.py tests/integration/test_name_repository.py tests/unit/test_team.py -v
```

Result before implementation: failed during collection with missing modules:

- `ModuleNotFoundError: No module named 'project_report.names'`
- `ModuleNotFoundError: No module named 'project_report.business'`

### GREEN evidence

Required command:

```powershell
python -m pytest tests/unit/test_names.py tests/integration/test_name_repository.py tests/unit/test_team.py -v
```

Result: `18 passed in 0.42s`.

Broader verification:

```powershell
python -m pytest -v
```

Result: `414 passed in 36.83s`.

### Commit

Implementation commit: `7a8a184`

### Concerns

- Original implementation note: `rapidfuzz` was declared in `pyproject.toml`, but it was not installed in this interpreter. The review fix below removes the temporary `difflib.SequenceMatcher` fallback and imports RapidFuzz directly.
- Task 5 intentionally provides validation/building primitives only. It does not orchestrate name generation, prompt registry integration, workflow execution, or PDF validation.

## Task 5 Review Fix Evidence

### Scope

Fixed only the three blocking review findings:

- Real user `ReportRequest.name` is no longer validated as a fictional `NameCandidate`.
- `TeamBuildInput.team_size` now rejects frozen sizes outside `5..9`.
- `project_report/names/similarity.py` imports RapidFuzz directly with no `difflib` fallback.

### RED evidence

Command:

```powershell
python -m pytest tests/unit/test_team.py tests/unit/test_names.py -v
```

Result before fixes: `6 failed, 14 passed in 0.48s`.

Expected failures covered:

- `team_size=3` and `team_size=10` did not raise `ValidationError`.
- User name `John Smith` was rejected as `forbidden first name: John`.
- User name `John Quincy Smith` was forced through `NameCandidate` parsing and failed on whitespace in the last-name part.
- Generated/user-name collision used the old duplicate-candidate path.
- Direct RapidFuzz behavior was hidden by the fallback when `rapidfuzz` was missing.

### GREEN evidence

Focused fix command:

```powershell
python -m pytest tests/unit/test_team.py tests/unit/test_names.py -v
```

Result after fixes: `20 passed in 0.46s`.

Required Task 5 command:

```powershell
python -m pytest tests/unit/test_names.py tests/integration/test_name_repository.py tests/unit/test_team.py -v
```

Result after fixes: `24 passed in 0.52s`.

Compile verification:

```powershell
python -m compileall -q project_report
```

Result: exit code `0`.

Whitespace verification:

```powershell
git diff --check
```

Result: exit code `0`; no whitespace errors. Git emitted CRLF-normalization warnings for modified files.

### Environment note

After removing the silent fallback, `rapidfuzz` failed visibly with `ModuleNotFoundError` in this interpreter. Installed the declared runtime dependency range with:

```powershell
python -m pip install "rapidfuzz>=3.9,<4"
```

Installed version: `rapidfuzz-3.14.5`.

## Task 5 Responsibilities Re-review Fix Evidence

### Scope

Fixed only the remaining responsibilities finding:

- `TeamMember` now carries structured `responsibilities`.
- `build_team()` assigns responsibilities to every generated member and to the real user member.
- Academic teams keep `role=None` and can render `Name | Responsibilities`.
- Corporate teams keep roles and can render `Name | Role | Responsibilities`.
- `role_required` remains internal control text and is not report content.
- No font-pool or style-task work was changed.

### RED evidence

Command:

```powershell
python -m pytest tests/unit/test_team.py -v
```

Result before implementation: `3 failed, 7 passed in 0.55s`.

Expected failures covered:

- Academic members had no `responsibilities` field.
- Corporate members, including the real user member, had no `responsibilities` field.
- `assets/prompts/tasks/team-composition.md` did not require the `Name | Responsibilities` and `Name | Role | Responsibilities` table contracts.

### GREEN evidence

Focused Task 5 team command:

```powershell
python -m pytest tests/unit/test_team.py -v
```

Result after fixes: `10 passed in 0.27s`.

Required Task 5 command:

```powershell
python -m pytest tests/unit/test_names.py tests/integration/test_name_repository.py tests/unit/test_team.py -v
```

Result after fixes: `25 passed in 0.45s`.

Compile verification:

```powershell
python -m compileall -q project_report
```

Result: exit code `0`.

Whitespace verification:

```powershell
git diff --check
```

Result: exit code `0`; no whitespace errors. Git emitted CRLF-normalization warnings for modified files.
