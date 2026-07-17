from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from project_report.errors import FrozenStateViolation
from project_report.models.input import ReportRequest, WordBudget
from project_report.models.state import RunManifest, canonical_hash
from project_report.typst.repair import (
    CompileRepairContext,
    repair_compile_failure,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def run_manifest(tmp_path: Path) -> RunManifest:
    request = ReportRequest(
        name="Avery Stone",
        organization="Northbridge Systems",
        position="Engineer",
        work_content="Validation",
        team_position=1,
        total_words=6,
        pdf_path=tmp_path / "paper.pdf",
    )
    budget = WordBudget(
        total=6,
        executive_summary=1,
        background_goals=1,
        team=1,
        technical_solution=1,
        outcomes=1,
        conclusion=1,
    )
    return RunManifest.create(request, budget, master_seed=17, task_id="task-14")


def _context(
    tmp_path: Path,
    manifest: RunManifest,
    source_text: str,
    *,
    extra_files: dict[str, str] | None = None,
) -> CompileRepairContext:
    root = tmp_path / "run"
    typst = root / "typst"
    typst.mkdir(parents=True)
    source = typst / "report.typ"
    source.write_text(source_text, encoding="utf-8")
    for name, content in (extra_files or {}).items():
        target = typst / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    artifact = root / "frozen" / "facts.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_text('{"fact":"approved"}', encoding="utf-8")
    return CompileRepairContext(
        executable=Path("typst"),
        source=source,
        output=root / "report.pdf",
        root=root,
        audit_dir=root / "compile-audit",
        style_id="style-14",
        skeleton="technical_whitepaper",
        manifest_hash=canonical_hash(manifest),
        input_hash=manifest.frozen_hashes["input"],
        report_hash="a" * 64,
        style_hash="b" * 64,
        artifact_hashes={str(artifact): _sha256(artifact)},
    )


def test_repair_rejects_changed_frozen_hashes(
    tmp_path: Path, run_manifest: RunManifest
) -> None:
    context = _context(tmp_path, run_manifest, "= Valid report")
    context.style_hash = "changed"

    with pytest.raises(FrozenStateViolation, match="style"):
        repair_compile_failure(run_manifest, context)

    assert not context.audit_dir.exists()


def test_repair_rejects_changed_manifest_input_report_and_artifact_hashes(
    tmp_path: Path, run_manifest: RunManifest
) -> None:
    fields = ("manifest_hash", "input_hash", "report_hash")
    for index, field in enumerate(fields):
        context = _context(tmp_path / str(index), run_manifest, "= Valid report")
        setattr(context, field, "changed")
        with pytest.raises(FrozenStateViolation, match=field.removesuffix("_hash")):
            repair_compile_failure(run_manifest, context)

    context = _context(tmp_path / "artifact", run_manifest, "= Valid report")
    artifact = Path(next(iter(context.artifact_hashes)))
    artifact.write_text('{"fact":"mutated"}', encoding="utf-8")
    with pytest.raises(FrozenStateViolation, match="artifact"):
        repair_compile_failure(run_manifest, context)


def test_real_unknown_variable_fault_is_repaired_locally_and_audited(
    tmp_path: Path, run_manifest: RunManifest
) -> None:
    context = _context(
        tmp_path,
        run_manifest,
        '#let repaired-value = task14_unknown_variable\n#repaired-value\n',
    )
    before = dict(context.artifact_hashes)

    attempt = repair_compile_failure(run_manifest, context)

    assert attempt.exit_code == 0, attempt.stderr
    assert context.output.is_file()
    assert "task14_unknown_variable" not in context.source.read_text(encoding="utf-8")
    assert context.artifact_hashes == before
    records = sorted(context.audit_dir.glob("attempt-*.json"))
    assert len(records) == 2
    failed = json.loads(records[0].read_text(encoding="utf-8"))
    repaired = json.loads(records[1].read_text(encoding="utf-8"))
    assert failed["diagnostics"][0]["message"] == (
        "unknown variable: task14_unknown_variable"
    )
    assert repaired["hypothesis"]["kind"] == "unknown_variable"
    assert repaired["minimal_change"]["replacement"] == "none"
    for payload in (failed, repaired):
        assert payload["command"]
        assert "stdout" in payload and "stderr" in payload
        assert payload["style_id"] == "style-14"
        assert payload["skeleton"] == "technical_whitepaper"
        assert payload["source_snapshot"]
        assert payload["hash_verification"]["ok"] is True


def test_real_unclosed_string_fault_is_repaired_with_one_closing_quote(
    tmp_path: Path, run_manifest: RunManifest
) -> None:
    context = _context(
        tmp_path,
        run_manifest,
        '#let escaped-value = "task local escaping fault\n#escaped-value\n',
    )

    attempt = repair_compile_failure(run_manifest, context)

    assert attempt.exit_code == 0, attempt.stderr
    repaired = context.source.read_text(encoding="utf-8")
    assert repaired.splitlines()[0].endswith('"')
    records = sorted(context.audit_dir.glob("attempt-*.json"))
    payload = json.loads(records[-1].read_text(encoding="utf-8"))
    assert payload["hypothesis"]["kind"] == "unclosed_string"
    assert payload["minimal_change"]["inserted"] == '"'


def test_three_distinct_failed_local_hypotheses_switch_to_boundary_diagnosis(
    tmp_path: Path,
    run_manifest: RunManifest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context = _context(tmp_path, run_manifest, "#first\n#second\n#third\n")
    messages = iter(("first", "second", "third", "fourth"))

    from project_report.typst import repair as repair_module
    from project_report.typst.compiler import CompileAttempt

    def always_fail(*args, **kwargs):
        name = next(messages)
        context.source.write_text(f"#{name}\n", encoding="utf-8")
        return CompileAttempt(
            command=("typst", "compile"),
            exit_code=1,
            stdout="",
            stderr=f"error: unknown variable: {name}\n  ┌─ typst/report.typ:1:2",
            source_hash=_sha256(context.source),
            output_hash=None,
        )

    monkeypatch.setattr(repair_module, "compile_typst", always_fail)
    attempt = repair_compile_failure(run_manifest, context)

    assert attempt.exit_code == 1
    boundary = json.loads(
        (context.audit_dir / "boundary-diagnosis.json").read_text(encoding="utf-8")
    )
    assert boundary["phase"] == "schema_component_boundary"
    assert len(boundary["failed_local_hypotheses"]) == 3
    assert len(set(boundary["failed_local_hypotheses"])) == 3
    assert boundary["rerandomized"] is False
