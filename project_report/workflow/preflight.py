from pydantic import BaseModel

from project_report.config import RuntimeConfig


class EnvironmentIssue(BaseModel):
    code: str
    message: str
    install_commands: tuple[str, ...] = ()
    verify_commands: tuple[str, ...] = ()


class PreflightResult(BaseModel):
    ok: bool
    issues: tuple[EnvironmentIssue, ...] = ()

    @property
    def error_codes(self) -> tuple[str, ...]:
        return tuple(issue.code for issue in self.issues)


def run_preflight(config: RuntimeConfig) -> PreflightResult:
    issues: list[EnvironmentIssue] = []
    if not config.typst_executable.is_file():
        issues.append(
            EnvironmentIssue(
                code="TYPST_EXECUTABLE_MISSING",
                message="Typst CLI is required to compile report.typ.",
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
    if not venv_python.is_file():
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
