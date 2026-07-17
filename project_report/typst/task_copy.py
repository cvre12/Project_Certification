from __future__ import annotations

from pathlib import Path
import shutil
from typing import Final

from project_report.style.skeleton_router import resolve_skeleton


_ASSET_ROOT: Final = Path(__file__).resolve().parents[2] / "assets" / "typst"
_COMPONENT_DIRECTORIES: Final = (
    "base",
    "content",
    "covers",
    "geometry",
    "sections",
    "titles",
)
_SKELETON_NAMES: Final = (
    "academic_journal",
    "technical_whitepaper",
    "consulting_report",
    "editorial_feature",
    "saas_documentation",
    "premium_proposal",
    "annual_report",
    "strategy_memo",
    "engineering_dossier",
    "brochure_report",
)
SKELETON_REGISTRY: Final = {
    name: _ASSET_ROOT / "skeletons" / f"{name}.typ"
    for name in _SKELETON_NAMES
}


def copy_task_typst_assets(skeleton: str, destination: Path) -> Path:
    """Copy the closed Typst dependency set for one task-local report.

    Skeleton resolution happens before creating the destination. The selected
    key can therefore never become an import path or filesystem traversal.
    """

    source = resolve_skeleton(skeleton, SKELETON_REGISTRY)
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(
            f"Typst run directory already exists: {destination}"
        )

    destination.mkdir(parents=True)
    for directory in _COMPONENT_DIRECTORIES:
        shutil.copytree(_ASSET_ROOT / directory, destination / directory)

    skeleton_dir = destination / "skeletons"
    skeleton_dir.mkdir()
    shutil.copy2(
        _ASSET_ROOT / "skeletons" / "common.typ",
        skeleton_dir / "common.typ",
    )
    selected = skeleton_dir / source.name
    shutil.copy2(source, selected)
    return selected


__all__ = ["SKELETON_REGISTRY", "copy_task_typst_assets"]
