"""Validate runtime distribution versions using only the Python standard library."""

from importlib import metadata
import json
from pathlib import Path
import re
import sys
import tomllib


_PROJECT_FILE = Path(__file__).resolve().parents[1] / "pyproject.toml"
_REQUIREMENT_PATTERN = re.compile(
    r"^\s*([A-Za-z0-9_.-]+)\s*>=\s*(\d+(?:\.\d+){0,2})\s*,\s*"
    r"<\s*(\d+(?:\.\d+){0,2})\s*$"
)
_DIRECT_URL_PATTERN = re.compile(
    r"^\s*([A-Za-z0-9_.-]+)\s*@\s*https?://\S+\s*$"
)


def _bound_tuple(version: str) -> tuple[int, int, int]:
    parts = [int(part) for part in version.split(".")]
    padded = (parts + [0, 0])[:3]
    return padded[0], padded[1], padded[2]


def _load_runtime_dependencies() -> tuple[
    tuple[str, tuple[int, int, int], tuple[int, int, int]], ...
]:
    project = tomllib.loads(_PROJECT_FILE.read_text(encoding="utf-8"))["project"]
    requirements = []
    for requirement in project["dependencies"]:
        if _DIRECT_URL_PATTERN.fullmatch(requirement) is not None:
            continue
        match = _REQUIREMENT_PATTERN.fullmatch(requirement)
        if match is None:
            raise ValueError(f"Unsupported runtime requirement format: {requirement}")
        requirements.append(
            (
                match.group(1),
                _bound_tuple(match.group(2)),
                _bound_tuple(match.group(3)),
            )
        )
    return tuple(requirements)


RUNTIME_DEPENDENCIES = _load_runtime_dependencies()


def _release_tuple(version: str) -> tuple[int, int, int] | None:
    match = re.fullmatch(r"\s*(\d+)\.(\d+)(?:\.(\d+))?\s*", version)
    if match is None:
        return None
    return (
        int(match.group(1)),
        int(match.group(2)),
        int(match.group(3) or 0),
    )


def find_dependency_issues() -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    for distribution, minimum, maximum in RUNTIME_DEPENDENCIES:
        try:
            installed = metadata.version(distribution)
        except metadata.PackageNotFoundError:
            issues.append(
                {
                    "distribution": distribution,
                    "reason": "missing",
                    "installed": "",
                }
            )
            continue
        release = _release_tuple(installed)
        if release is None or not (minimum <= release < maximum):
            issues.append(
                {
                    "distribution": distribution,
                    "reason": "unsupported_version",
                    "installed": installed,
                }
            )
    return issues


def main() -> int:
    issues = find_dependency_issues()
    print(json.dumps(issues, ensure_ascii=False))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
