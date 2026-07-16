from dataclasses import dataclass
from pathlib import Path
import re
import subprocess

from project_report.config import RuntimeConfig


_DEPENDENCY_CHECKER = (
    Path(__file__).resolve().parents[2] / "scripts" / "check_runtime_dependencies.py"
)


@dataclass(frozen=True, slots=True)
class EnvironmentIssue:
    code: str
    message: str
    install_commands: tuple[str, ...] = ()
    verify_commands: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PreflightResult:
    ok: bool
    issues: tuple[EnvironmentIssue, ...] = ()

    @property
    def error_codes(self) -> tuple[str, ...]:
        return tuple(issue.code for issue in self.issues)


def _supports_version(
    command: list[str],
    version_pattern: str,
    minimum: tuple[int, int],
) -> bool:
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    if completed.returncode != 0:
        return False
    output = f"{completed.stdout}\n{completed.stderr}"
    match = re.search(version_pattern, output, flags=re.IGNORECASE)
    if match is None:
        return False
    return (int(match.group(1)), int(match.group(2))) >= minimum


def _command_succeeds(command: list[str]) -> bool:
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return completed.returncode == 0


def run_preflight(config: RuntimeConfig) -> PreflightResult:
    issues: list[EnvironmentIssue] = []
    typst_usable = config.typst_executable.is_file() and _supports_version(
        [str(config.typst_executable), "--version"],
        r"\btypst\s+(\d+)\.(\d+)(?:\.\d+)?",
        (0, 14),
    )
    if not typst_usable:
        issues.append(
            EnvironmentIssue(
                code="TYPST_EXECUTABLE_MISSING",
                message="Typst CLI 0.14 or newer is required to compile report.typ.",
                install_commands=("winget install --id Typst.Typst -e",),
                verify_commands=("typst --version",),
            )
        )
    if not config.source_dify_yaml.is_file():
        issues.append(
            EnvironmentIssue(
                code="DIFY_SOURCE_MISSING",
                message="The read-only Dify migration source is missing.",
            )
        )
    venv_python = config.skill_root / ".venv" / "Scripts" / "python.exe"
    python_usable = venv_python.is_file() and _supports_version(
        [str(venv_python), "--version"],
        r"\bPython\s+(\d+)\.(\d+)(?:\.\d+)?",
        (3, 11),
    )
    versions_usable = python_usable and _command_succeeds(
        [str(venv_python), str(_DEPENDENCY_CHECKER)]
    )
    dependencies_usable = versions_usable and _command_succeeds(
        [
            str(venv_python),
            "-c",
            "import pydantic, yaml, fitz, rapidfuzz, jinja2",
        ]
    )
    environment_usable = dependencies_usable and _command_succeeds(
        [str(venv_python), "-m", "pip", "check"]
    )
    if not environment_usable:
        issues.append(
            EnvironmentIssue(
                code="PYTHON_ENV_MISSING",
                message=(
                    "Create the Skill virtual environment and install its Python "
                    "dependencies."
                ),
                install_commands=(
                    "python -m venv .venv",
                    r".\.venv\Scripts\python.exe -m pip install --upgrade pip",
                    r".\.venv\Scripts\python.exe -m pip install -e .",
                ),
                verify_commands=(
                    r".\.venv\Scripts\python.exe --version",
                    r".\.venv\Scripts\python.exe -m pip check",
                ),
            )
        )
    return PreflightResult(ok=not issues, issues=tuple(issues))
