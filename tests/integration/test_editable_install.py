import os
from pathlib import Path
import shutil
import subprocess
import sys


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def _repository_build_metadata() -> set[Path]:
    metadata = set(REPOSITORY_ROOT.glob("*.egg-info"))
    metadata.update(
        path for name in ("build", "dist") if (path := REPOSITORY_ROOT / name).exists()
    )
    return metadata


def test_editable_install_discovers_only_project_report_packages(tmp_path: Path) -> None:
    project = tmp_path / "editable-project"
    project.mkdir()
    shutil.copy2(REPOSITORY_ROOT / "pyproject.toml", project / "pyproject.toml")
    package = project / "project_report"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    sentinel = project / "project_report_tools"
    sentinel.mkdir()
    (sentinel / "__init__.py").write_text("", encoding="utf-8")
    tests_package = project / "tests"
    tests_package.mkdir()
    (tests_package / "__init__.py").write_text("", encoding="utf-8")
    (project / "assets" / "prompts").mkdir(parents=True)
    (project / "assets" / "prompts" / "dummy.txt").write_text("asset", encoding="utf-8")
    (project / "references").mkdir()
    (project / "references" / "dummy.txt").write_text("reference", encoding="utf-8")

    temporary = tmp_path / "pip-temporary"
    cache = tmp_path / "pip-cache"
    temporary.mkdir()
    cache.mkdir()
    environment = os.environ.copy()
    environment.update(
        {
            "PIP_CACHE_DIR": str(cache),
            "TEMP": str(temporary),
            "TMP": str(temporary),
            "TMPDIR": str(temporary),
        }
    )
    metadata_before = _repository_build_metadata()

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-e",
            str(project),
            "--dry-run",
            "--no-deps",
            "--no-build-isolation",
        ],
        cwd=project,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    output = f"{completed.stdout}\n{completed.stderr}"
    assert completed.returncode == 0, output
    assert "Multiple top-level packages discovered" not in output
    assert _repository_build_metadata() == metadata_before
    assert all(path.is_relative_to(tmp_path) for path in project.rglob("*.egg-info"))

    metadata = tmp_path / "generated-metadata"
    metadata.mkdir()
    egg_info = subprocess.run(
        [
            sys.executable,
            "-c",
            "from setuptools import setup; setup()",
            "egg_info",
            "--egg-base",
            str(metadata),
        ],
        cwd=project,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    egg_info_output = f"{egg_info.stdout}\n{egg_info.stderr}"
    assert egg_info.returncode == 0, egg_info_output
    top_level_files = list(metadata.glob("*.egg-info/top_level.txt"))
    assert len(top_level_files) == 1, egg_info_output
    assert top_level_files[0].read_text(encoding="utf-8").splitlines() == [
        "project_report"
    ]
