from __future__ import annotations

from pathlib import Path
import subprocess

import pytest

from project_report.typst.compiler import compile_typst
from project_report.typst.diagnostics import (
    parse_all_typst_diagnostics,
    parse_typst_diagnostics,
)


def test_parses_file_line_column_and_message() -> None:
    diagnostic = parse_typst_diagnostics(
        "error: unknown variable: title_fg\n  ┌─ report.typ:42:17"
    )

    assert diagnostic.severity == "error"
    assert diagnostic.message == "unknown variable: title_fg"
    assert diagnostic.file == "report.typ"
    assert diagnostic.line == 42
    assert diagnostic.column == 17


def test_parses_multiple_diagnostics_without_losing_audit_order() -> None:
    diagnostics = parse_all_typst_diagnostics(
        "error: unknown variable: first\n"
        "  ┌─ report.typ:4:9\n"
        "error: unclosed string\n"
        "  ┌─ document.typ:8:14\n"
        "warning: unused label\n"
        "  ┌─ components/card.typ:12:3"
    )

    assert [item.message for item in diagnostics] == [
        "unknown variable: first",
        "unclosed string",
        "unused label",
    ]
    assert [item.file for item in diagnostics] == [
        "report.typ",
        "document.typ",
        "components/card.typ",
    ]


def test_compile_attempt_captures_exact_process_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "report.typ"
    output = tmp_path / "report.pdf"
    source.write_text("#set page(width: 10pt)", encoding="utf-8")

    def completed(command, **kwargs):
        assert kwargs["cwd"] == tmp_path
        assert kwargs["timeout"] == 7
        output.write_bytes(b"pdf-output")
        return subprocess.CompletedProcess(command, 2, "captured-out", "captured-err")

    monkeypatch.setattr(subprocess, "run", completed)
    attempt = compile_typst(
        Path("typst.exe"), source, output, tmp_path, timeout_seconds=7
    )

    assert attempt.command == (
        "typst.exe",
        "compile",
        "--root",
        str(tmp_path),
        str(source),
        str(output),
    )
    assert attempt.exit_code == 2
    assert attempt.stdout == "captured-out"
    assert attempt.stderr == "captured-err"
    assert attempt.source_hash is not None
    assert attempt.output_hash is not None
    assert attempt.timed_out is False
    assert attempt.launch_error is None


def test_compile_attempt_records_timeout_without_hiding_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "report.typ"
    source.write_text("= Report", encoding="utf-8")

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(
            cmd=args[0], timeout=3, output=b"partial-out", stderr=b"partial-err"
        )

    monkeypatch.setattr(subprocess, "run", timeout)
    attempt = compile_typst(
        Path("typst.exe"), source, tmp_path / "report.pdf", tmp_path,
        timeout_seconds=3,
    )

    assert attempt.exit_code is None
    assert attempt.stdout == "partial-out"
    assert attempt.stderr == "partial-err"
    assert attempt.timed_out is True
    assert attempt.launch_error is None


def test_compile_attempt_records_launch_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "report.typ"
    source.write_text("= Report", encoding="utf-8")

    def missing(*args, **kwargs):
        raise FileNotFoundError(2, "The system cannot find the file specified")

    monkeypatch.setattr(subprocess, "run", missing)
    attempt = compile_typst(
        tmp_path / "missing-typst.exe",
        source,
        tmp_path / "report.pdf",
        tmp_path,
    )

    assert attempt.exit_code is None
    assert attempt.timed_out is False
    assert "FileNotFoundError" in (attempt.launch_error or "")
    assert "cannot find" in attempt.stderr.lower()


def test_failed_compile_does_not_report_a_stale_output_hash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "report.typ"
    output = tmp_path / "report.pdf"
    source.write_text("#missing", encoding="utf-8")
    output.write_bytes(b"stale-pdf")

    def failed(command, **kwargs):
        assert not output.exists()
        return subprocess.CompletedProcess(command, 1, "", "error: failed")

    monkeypatch.setattr(subprocess, "run", failed)
    attempt = compile_typst(Path("typst.exe"), source, output, tmp_path)

    assert attempt.exit_code == 1
    assert attempt.output_hash is None
    assert not output.exists()
