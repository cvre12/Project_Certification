from pathlib import Path

from project_report.config import RuntimeConfig
from project_report.workflow.preflight import run_preflight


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
