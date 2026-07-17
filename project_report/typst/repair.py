from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
from typing import Mapping

from project_report.errors import FrozenStateViolation
from project_report.models.state import RunManifest, canonical_hash
from project_report.typst.compiler import CompileAttempt, compile_typst, sha256_file
from project_report.typst.diagnostics import (
    TypstDiagnostic,
    parse_all_typst_diagnostics,
)


_UNKNOWN_VARIABLE = re.compile(r"unknown variable:\s*([A-Za-z_][\w-]*)")


def _comparison_path(path: Path) -> Path:
    text = str(path)
    if text.startswith("\\\\?\\UNC\\"):
        text = "\\\\" + text[8:]
    elif text.startswith("\\\\?\\"):
        text = text[4:]
    return Path(text)


@dataclass(frozen=True, slots=True)
class RepairHypothesis:
    hypothesis_id: str
    kind: str
    diagnostic_file: str | None
    diagnostic_line: int | None
    diagnostic_column: int | None
    rationale: str


@dataclass(slots=True)
class CompileRepairContext:
    executable: Path
    source: Path
    output: Path
    root: Path
    audit_dir: Path
    style_id: str
    skeleton: str
    manifest_hash: str
    input_hash: str
    report_hash: str
    style_hash: str
    artifact_hashes: Mapping[str, str]
    timeout_seconds: float = 120
    max_local_hypotheses: int = 3
    _frozen_snapshot: dict[str, object] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.executable = Path(self.executable)
        self.source = Path(self.source)
        self.output = Path(self.output)
        self.root = Path(self.root)
        self.audit_dir = Path(self.audit_dir)
        self.artifact_hashes = dict(self.artifact_hashes)
        self._frozen_snapshot = {
            "manifest": self.manifest_hash,
            "input": self.input_hash,
            "report": self.report_hash,
            "style": self.style_hash,
            "artifacts": dict(self.artifact_hashes),
        }


def _contained_typst_path(context: CompileRepairContext, file: str | None) -> Path:
    root = _comparison_path(context.root.resolve())
    if file is None:
        candidate = _comparison_path(context.source.resolve())
    else:
        supplied = _comparison_path(Path(file))
        candidate = (
            _comparison_path(supplied.resolve())
            if supplied.is_absolute()
            else _comparison_path((root / supplied).resolve())
        )
        if not candidate.is_file():
            candidate = _comparison_path(
                (context.source.parent / supplied).resolve()
            )
    try:
        candidate.relative_to(root)
    except ValueError as error:
        raise FrozenStateViolation(
            f"diagnostic path escapes the task-local Typst root: {file}"
        ) from error
    if candidate.suffix.lower() != ".typ" or not candidate.is_file():
        raise FrozenStateViolation(
            f"repair target must be an existing task-local .typ file: {file}"
        )
    return candidate


def _verify_frozen_state(
    manifest: RunManifest, context: CompileRepairContext
) -> dict[str, object]:
    expected = context._frozen_snapshot
    observed = {
        "manifest": context.manifest_hash,
        "input": context.input_hash,
        "report": context.report_hash,
        "style": context.style_hash,
        "artifacts": dict(context.artifact_hashes),
    }
    changed = [key for key in expected if observed[key] != expected[key]]
    if canonical_hash(manifest) != context.manifest_hash:
        changed.append("manifest")
    if manifest.frozen_hashes.get("input") != context.input_hash:
        changed.append("input")

    artifact_mismatches: list[str] = []
    for raw_path, expected_hash in context.artifact_hashes.items():
        path = Path(raw_path)
        actual_hash = sha256_file(path) if path.is_file() else None
        if actual_hash != expected_hash:
            artifact_mismatches.append(raw_path)
    if artifact_mismatches:
        changed.append("artifact")

    changed = sorted(set(changed))
    if changed:
        raise FrozenStateViolation(
            "compile repair observed changed frozen state: " + ", ".join(changed)
        )
    return {
        "ok": True,
        "manifest_hash": context.manifest_hash,
        "input_hash": context.input_hash,
        "report_hash": context.report_hash,
        "style_hash": context.style_hash,
        "artifact_hashes": dict(context.artifact_hashes),
    }


def _line_has_unclosed_string(
    context: CompileRepairContext, diagnostic: TypstDiagnostic
) -> bool:
    try:
        target = _contained_typst_path(context, diagnostic.file)
        line = target.read_text(encoding="utf-8").splitlines()[
            (diagnostic.line or 1) - 1
        ]
    except (FrozenStateViolation, IndexError):
        return False
    unescaped_quotes = 0
    escaped = False
    for character in line:
        if escaped:
            escaped = False
        elif character == "\\":
            escaped = True
        elif character == '"':
            unescaped_quotes += 1
    return unescaped_quotes % 2 == 1


def _hypothesis(
    context: CompileRepairContext, diagnostic: TypstDiagnostic
) -> RepairHypothesis | None:
    unknown = _UNKNOWN_VARIABLE.search(diagnostic.message)
    if unknown:
        name = unknown.group(1)
        return RepairHypothesis(
            hypothesis_id=(
                f"unknown-variable:{diagnostic.file}:{diagnostic.line}:"
                f"{diagnostic.column}:{name}"
            ),
            kind="unknown_variable",
            diagnostic_file=diagnostic.file,
            diagnostic_line=diagnostic.line,
            diagnostic_column=diagnostic.column,
            rationale=f"Replace only the unresolved local identifier {name!r} with none.",
        )
    if (
        "unclosed string" in diagnostic.message.lower()
        or (
            diagnostic.message.lower()
            in {"expected expression", "expected semicolon or line break"}
            and _line_has_unclosed_string(context, diagnostic)
        )
    ):
        return RepairHypothesis(
            hypothesis_id=(
                f"unclosed-string:{diagnostic.file}:{diagnostic.line}:"
                f"{diagnostic.column}"
            ),
            kind="unclosed_string",
            diagnostic_file=diagnostic.file,
            diagnostic_line=diagnostic.line,
            diagnostic_column=diagnostic.column,
            rationale="Close the diagnosed task-local string literal with one quote.",
        )
    return None


def _apply_hypothesis(
    context: CompileRepairContext,
    diagnostic: TypstDiagnostic,
    hypothesis: RepairHypothesis,
) -> dict[str, object]:
    target = _contained_typst_path(context, diagnostic.file)
    text = target.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    line_index = (diagnostic.line or 1) - 1
    if line_index < 0 or line_index >= len(lines):
        raise ValueError("diagnostic line is outside the repair target")

    before_hash = sha256_file(target)
    if hypothesis.kind == "unknown_variable":
        match = _UNKNOWN_VARIABLE.search(diagnostic.message)
        if match is None:
            raise ValueError("unknown-variable hypothesis lacks an identifier")
        name = match.group(1)
        pattern = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")
        repaired_line, count = pattern.subn("none", lines[line_index], count=1)
        if count != 1:
            raise ValueError("diagnosed unknown variable is absent from its source line")
        lines[line_index] = repaired_line
        minimal_change: dict[str, object] = {
            "file": str(target.relative_to(context.root)),
            "line": diagnostic.line,
            "replaced": name,
            "replacement": "none",
        }
    elif hypothesis.kind == "unclosed_string":
        body = lines[line_index]
        ending = "\n" if body.endswith("\n") else ""
        if ending:
            body = body[:-1]
        if body.endswith("\r"):
            body = body[:-1]
            ending = "\r" + ending
        lines[line_index] = body + '"' + ending
        minimal_change = {
            "file": str(target.relative_to(context.root)),
            "line": diagnostic.line,
            "inserted": '"',
        }
    else:
        raise ValueError(f"unsupported repair hypothesis: {hypothesis.kind}")

    target.write_text("".join(lines), encoding="utf-8")
    minimal_change["before_hash"] = before_hash
    minimal_change["after_hash"] = sha256_file(target)
    return minimal_change


def _snapshot_source(
    context: CompileRepairContext, attempt_number: int
) -> tuple[str, str]:
    snapshot_dir = context.audit_dir / "source-snapshots"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    snapshot = snapshot_dir / f"attempt-{attempt_number:03d}-report.typ"
    snapshot.write_bytes(context.source.read_bytes())
    return str(snapshot.relative_to(context.root)), sha256_file(snapshot)


def _persist_attempt(
    context: CompileRepairContext,
    attempt_number: int,
    attempt: CompileAttempt,
    diagnostics: tuple[TypstDiagnostic, ...],
    hash_verification: Mapping[str, object],
    hypothesis: RepairHypothesis | None,
    minimal_change: Mapping[str, object] | None,
) -> None:
    context.audit_dir.mkdir(parents=True, exist_ok=True)
    snapshot, snapshot_hash = _snapshot_source(context, attempt_number)
    payload = {
        "attempt": attempt_number,
        "command": list(attempt.command),
        "stdout": attempt.stdout,
        "stderr": attempt.stderr,
        "exit_code": attempt.exit_code,
        "timed_out": attempt.timed_out,
        "launch_error": attempt.launch_error,
        "duration_seconds": attempt.duration_seconds,
        "source_hash": attempt.source_hash,
        "output_hash": attempt.output_hash,
        "diagnostics": [asdict(item) for item in diagnostics],
        "style_id": context.style_id,
        "skeleton": context.skeleton,
        "source_snapshot": snapshot,
        "source_snapshot_hash": snapshot_hash,
        "hypothesis": asdict(hypothesis) if hypothesis else None,
        "minimal_change": dict(minimal_change) if minimal_change else None,
        "hash_verification": dict(hash_verification),
    }
    target = context.audit_dir / f"attempt-{attempt_number:03d}.json"
    target.write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )


def _persist_boundary_diagnosis(
    context: CompileRepairContext,
    failed_hypotheses: list[str],
    diagnostics: tuple[TypstDiagnostic, ...],
    hash_verification: Mapping[str, object],
) -> None:
    payload = {
        "phase": "schema_component_boundary",
        "reason": "three distinct task-local hypotheses failed",
        "failed_local_hypotheses": failed_hypotheses,
        "diagnostics": [asdict(item) for item in diagnostics],
        "style_id": context.style_id,
        "skeleton": context.skeleton,
        "rerandomized": False,
        "hash_verification": dict(hash_verification),
    }
    (context.audit_dir / "boundary-diagnosis.json").write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )


def repair_compile_failure(
    manifest: RunManifest, context: CompileRepairContext
) -> CompileAttempt:
    """Compile and deterministically repair only the task-local Typst copy."""

    hash_verification = _verify_frozen_state(manifest, context)
    attempted_hypotheses: list[str] = []
    pending_hypothesis: RepairHypothesis | None = None
    pending_change: Mapping[str, object] | None = None
    attempt_number = 0

    while True:
        hash_verification = _verify_frozen_state(manifest, context)
        attempt_number += 1
        attempt = compile_typst(
            context.executable,
            context.source,
            context.output,
            context.root,
            timeout_seconds=context.timeout_seconds,
        )
        diagnostics = parse_all_typst_diagnostics(attempt.stderr)
        hash_verification = _verify_frozen_state(manifest, context)
        _persist_attempt(
            context,
            attempt_number,
            attempt,
            diagnostics,
            hash_verification,
            pending_hypothesis,
            pending_change,
        )
        if attempt.succeeded:
            return attempt
        if attempt.timed_out or attempt.launch_error:
            return attempt

        candidate = next(
            (
                (diagnostic, hypothesis)
                for diagnostic in diagnostics
                if (hypothesis := _hypothesis(context, diagnostic)) is not None
                and hypothesis.hypothesis_id not in attempted_hypotheses
            ),
            None,
        )
        if candidate is None:
            return attempt
        diagnostic, pending_hypothesis = candidate
        attempted_hypotheses.append(pending_hypothesis.hypothesis_id)
        if len(attempted_hypotheses) > context.max_local_hypotheses:
            _persist_boundary_diagnosis(
                context,
                attempted_hypotheses[: context.max_local_hypotheses],
                diagnostics,
                hash_verification,
            )
            return attempt
        pending_change = _apply_hypothesis(
            context, diagnostic, pending_hypothesis
        )
        _verify_frozen_state(manifest, context)
        if len(attempted_hypotheses) == context.max_local_hypotheses:
            # The third distinct local hypothesis gets one compile trial. A
            # subsequent failure is classified at the schema/component boundary.
            continue

        if attempt_number > context.max_local_hypotheses + 1:
            return attempt


__all__ = [
    "CompileRepairContext",
    "RepairHypothesis",
    "repair_compile_failure",
]
