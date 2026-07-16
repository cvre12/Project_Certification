import json
from pathlib import Path
import subprocess
import sys
import venv


SCRIPT = Path("scripts/check_environment.ps1").resolve()

DEPENDENCIES = {
    "pydantic": ("pydantic", "2.8.0"),
    "PyYAML": ("yaml", "6.0.0"),
    "PyMuPDF": ("fitz", "1.24.0"),
    "rapidfuzz": ("rapidfuzz", "3.9.0"),
    "Jinja2": ("jinja2", "3.1.0"),
}


def _write_version_command(path: Path, output: str) -> None:
    path.write_text(f"@echo off\necho {output}\n", encoding="ascii")


def _run_launcher(
    tmp_path: Path,
    python_version: str,
    typst_version: str,
    skill_root: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    python_command = tmp_path / "python.cmd"
    typst_command = tmp_path / "typst.cmd"
    _write_version_command(python_command, python_version)
    _write_version_command(typst_command, typst_version)
    return subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SCRIPT),
            "-PythonCommand",
            str(python_command),
            "-TypstCommand",
            str(typst_command),
            "-SkillRoot",
            str(skill_root or tmp_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )


def _issues(result: subprocess.CompletedProcess[str]) -> list[dict[str, object]]:
    payload = json.loads(result.stdout)
    return payload if isinstance(payload, list) else [payload]


def _create_fake_venv_with_dependencies(
    skill_root: Path,
    overrides: dict[str, str] | None = None,
) -> None:
    venv.EnvBuilder(with_pip=True).create(skill_root / ".venv")
    site_packages = skill_root / ".venv" / "Lib" / "site-packages"
    versions = {name: version for name, (_, version) in DEPENDENCIES.items()}
    versions.update(overrides or {})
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


def test_powershell_launcher_can_guide_missing_python_and_typst() -> None:
    script = Path("scripts/check_environment.ps1").read_text(encoding="utf-8")
    assert "Get-Command python" in script
    assert "Get-Command typst" in script
    assert "winget install --id Python.Python.3.13 -e" in script
    assert "winget install --id Typst.Typst -e" in script


def test_powershell_launcher_rejects_unsupported_python_version(tmp_path: Path) -> None:
    result = _run_launcher(tmp_path, "Python 3.10.9", "typst 0.14.0")

    assert result.returncode == 2
    python_issue = next(issue for issue in _issues(result) if issue["component"] == "Python")
    assert python_issue["detected"] == "3.10.9"
    assert python_issue["install"] == "winget install --id Python.Python.3.13 -e"


def test_powershell_launcher_rejects_unsupported_typst_version(tmp_path: Path) -> None:
    result = _run_launcher(tmp_path, "Python 3.13.0", "typst 0.13.1")

    assert result.returncode == 2
    typst_issue = next(issue for issue in _issues(result) if issue["component"] == "Typst")
    assert typst_issue["detected"] == "0.13.1"
    assert typst_issue["verify"] == "typst --version"


def test_powershell_launcher_reports_incomplete_venv_dependencies(tmp_path: Path) -> None:
    venv.EnvBuilder(with_pip=False).create(tmp_path / ".venv")

    result = _run_launcher(tmp_path, "Python 3.13.0", "typst 0.14.0")

    assert result.returncode == 2
    issue = next(
        item for item in _issues(result) if item["component"] == "Python environment"
    )
    assert "python -m venv .venv" in issue["install"]
    assert r".\.venv\Scripts\python.exe -m pip check" in issue["verify"]


def test_python_preflight_imports_without_site_packages() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-S",
            "-c",
            "from project_report.config import RuntimeConfig; "
            "from project_report.workflow.preflight import run_preflight",
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_powershell_launcher_defaults_skill_root_to_repository(tmp_path: Path) -> None:
    python_command = tmp_path / "python.cmd"
    typst_command = tmp_path / "typst.cmd"
    _write_version_command(python_command, "Python 3.13.0")
    _write_version_command(typst_command, "typst 0.14.0")

    result = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SCRIPT),
            "-PythonCommand",
            str(python_command),
            "-TypstCommand",
            str(typst_command),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 2
    assert any(
        issue["component"] == "Python environment" for issue in _issues(result)
    )


def test_powershell_launcher_rejects_present_but_unsupported_dependency(
    tmp_path: Path,
) -> None:
    _create_fake_venv_with_dependencies(tmp_path, {"pydantic": "2.7.9"})

    result = _run_launcher(tmp_path, "Python 3.13.0", "typst 0.14.0")

    assert result.returncode == 2
    issue = next(
        item for item in _issues(result) if item["component"] == "Python environment"
    )
    assert "dependencies" in issue["reason"]
    assert r".\.venv\Scripts\python.exe -m pip install -e ." in issue["install"]
