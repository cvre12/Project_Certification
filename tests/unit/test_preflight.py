import json
import os
from pathlib import Path
import subprocess
import sys
import venv

import pytest

from project_report.config import RuntimeConfig
from project_report.workflow.preflight import run_preflight


DEPENDENCIES = {
    "pydantic": ("pydantic", "2.8.0"),
    "PyYAML": ("yaml", "6.0.0"),
    "PyMuPDF": ("fitz", "1.24.0"),
    "rapidfuzz": ("rapidfuzz", "3.9.0"),
    "Jinja2": ("jinja2", "3.1.0"),
}


def _install_fake_dependencies(
    site_packages: Path,
    overrides: dict[str, str] | None = None,
) -> None:
    versions = {name: version for name, (_, version) in DEPENDENCIES.items()}
    versions.update(overrides or {})
    site_packages.mkdir(parents=True, exist_ok=True)
    for distribution, (module_name, _) in DEPENDENCIES.items():
        (site_packages / f"{module_name}.py").write_text("", encoding="utf-8")
        version = versions[distribution]
        metadata = (
            site_packages
            / f"{distribution.replace('-', '_')}-{version}.dist-info"
            / "METADATA"
        )
        metadata.parent.mkdir(parents=True, exist_ok=True)
        metadata.write_text(
            "Metadata-Version: 2.1\n"
            f"Name: {distribution}\n"
            f"Version: {version}\n",
            encoding="utf-8",
        )


def _create_complete_fake_venv(
    skill_root: Path,
    overrides: dict[str, str] | None = None,
) -> None:
    venv.EnvBuilder(with_pip=True).create(skill_root / ".venv")
    _install_fake_dependencies(skill_root / ".venv" / "Lib" / "site-packages", overrides)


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


def test_preflight_rejects_present_but_unsupported_dependency(tmp_path: Path) -> None:
    source = tmp_path / "workflow.yml"
    source.write_text("workflow: test\n", encoding="utf-8")
    typst = tmp_path / "typst.cmd"
    _write_version_command(typst, "typst 0.14.0")
    _create_complete_fake_venv(tmp_path, {"pydantic": "2.7.9"})

    result = run_preflight(
        RuntimeConfig(
            skill_root=tmp_path,
            source_dify_yaml=source,
            typst_executable=typst,
        )
    )

    assert "PYTHON_ENV_MISSING" in result.error_codes


@pytest.mark.parametrize(
    ("distribution", "unsupported_version"),
    [
        ("pydantic", "2.7.9"),
        ("PyYAML", "5.4.1"),
        ("PyMuPDF", "1.23.9"),
        ("rapidfuzz", "3.8.1"),
        ("Jinja2", "3.0.3"),
        ("pydantic", "2.8.0rc1"),
        ("pydantic", "2.8.0-not-a-valid-version"),
    ],
)
def test_dependency_gate_rejects_each_unsupported_runtime_distribution(
    tmp_path: Path,
    distribution: str,
    unsupported_version: str,
) -> None:
    site_packages = tmp_path / "site-packages"
    _install_fake_dependencies(site_packages, {distribution: unsupported_version})
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(site_packages)

    result = subprocess.run(
        [sys.executable, "-S", "scripts/check_runtime_dependencies.py"],
        capture_output=True,
        text=True,
        check=False,
        env=environment,
    )

    assert result.returncode == 1
    issues = json.loads(result.stdout)
    assert any(
        issue["distribution"] == distribution
        and issue["reason"] == "unsupported_version"
        for issue in issues
    )


def test_dependency_gate_skips_pep508_direct_url_entries_without_crashing(
    tmp_path: Path,
) -> None:
    site_packages = tmp_path / "site-packages"
    _install_fake_dependencies(site_packages)
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(site_packages)

    result = subprocess.run(
        [sys.executable, "-S", "scripts/check_runtime_dependencies.py"],
        capture_output=True,
        text=True,
        check=False,
        env=environment,
    )

    issues = json.loads(result.stdout)
    assert "Traceback" not in result.stderr
    assert all(issue["distribution"] != "en-core-web-sm" for issue in issues)
