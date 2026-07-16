from pathlib import Path
import venv

from project_report.config import RuntimeConfig
from project_report.workflow.preflight import run_preflight


def _write_version_command(path: Path, output: str, exit_code: int = 0) -> None:
    path.write_text(
        f"@echo off\necho {output}\nexit /b {exit_code}\n",
        encoding="ascii",
    )


def test_preflight_reports_missing_typst(tmp_path: Path) -> None:
    config = RuntimeConfig(
        skill_root=tmp_path,
        source_dify_yaml=tmp_path / "workflow.yml",
        typst_executable=tmp_path / "missing-typst.exe",
    )
    result = run_preflight(config)
    assert result.ok is False
    assert "TYPST_EXECUTABLE_MISSING" in result.error_codes
    issue = next(item for item in result.issues if item.code == "TYPST_EXECUTABLE_MISSING")
    assert "winget install --id Typst.Typst -e" in issue.install_commands
    assert "typst --version" in issue.verify_commands


def test_preflight_guides_python_environment_setup(tmp_path: Path) -> None:
    config = RuntimeConfig(
        skill_root=Path(r"F:\Project_Certification\project-report-pdf"),
        source_dify_yaml=tmp_path / "workflow.yml",
        typst_executable=tmp_path / "typst.exe",
    )
    result = run_preflight(config)
    commands = "\n".join(command for issue in result.issues for command in issue.install_commands)
    assert "python -m venv .venv" in commands
    assert r".\.venv\Scripts\python.exe -m pip install -e ." in commands


def test_preflight_rejects_unsupported_typst_version(tmp_path: Path) -> None:
    source = tmp_path / "workflow.yml"
    source.write_text("workflow: test\n", encoding="utf-8")
    typst = tmp_path / "typst.cmd"
    _write_version_command(typst, "typst 0.13.1")

    result = run_preflight(
        RuntimeConfig(
            skill_root=tmp_path,
            source_dify_yaml=source,
            typst_executable=typst,
        )
    )

    assert "TYPST_EXECUTABLE_MISSING" in result.error_codes
    issue = next(item for item in result.issues if item.code == "TYPST_EXECUTABLE_MISSING")
    assert "0.14" in issue.message


def test_preflight_rejects_failed_typst_version_command(tmp_path: Path) -> None:
    typst = tmp_path / "typst.cmd"
    _write_version_command(typst, "typst failed", exit_code=1)

    result = run_preflight(
        RuntimeConfig(
            skill_root=tmp_path,
            source_dify_yaml=tmp_path / "workflow.yml",
            typst_executable=typst,
        )
    )

    assert "TYPST_EXECUTABLE_MISSING" in result.error_codes


def test_preflight_reports_incomplete_virtual_environment(tmp_path: Path) -> None:
    source = tmp_path / "workflow.yml"
    source.write_text("workflow: test\n", encoding="utf-8")
    typst = tmp_path / "typst.cmd"
    _write_version_command(typst, "typst 0.14.0")
    venv.EnvBuilder(with_pip=False).create(tmp_path / ".venv")

    result = run_preflight(
        RuntimeConfig(
            skill_root=tmp_path,
            source_dify_yaml=source,
            typst_executable=typst,
        )
    )

    assert "PYTHON_ENV_MISSING" in result.error_codes
    issue = next(item for item in result.issues if item.code == "PYTHON_ENV_MISSING")
    assert r".\.venv\Scripts\python.exe -m pip check" in issue.verify_commands
