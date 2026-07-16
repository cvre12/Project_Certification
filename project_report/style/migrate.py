from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Final

from project_report.style.models import StyleRegistry


FONT_FAMILIES: Final[tuple[str, ...]] = (
    "Times New Roman",
    "Arial",
    "Calibri",
    "Computer Modern",
    "New Computer Modern",
    "Georgia",
)
TYPED_ORACLE_FIELDS: Final[tuple[str, ...]] = (
    "title_systems",
    "section_openings",
    "section_shells",
    "cover_layouts",
    "summary_treatments",
    "divider_systems",
    "list_treatments",
    "table_styles",
    "spacing_rhythms",
    "page_side_margins",
    "typography_modes",
    "title_decoration_modes",
    "restrained_geometry_motifs",
    "subtitle_modes",
    "palettes",
    "skeleton_profiles",
)
_ORACLE_RUNNER: Final[str] = r"""
import contextlib
import inspect
import io
import json
import runpy
import sys

captured = io.StringIO()
with contextlib.redirect_stdout(captured):
    namespace = runpy.run_path(sys.argv[1], run_name="_dify_style_registry_oracle")
    main = namespace["main"]
    empty_overrides = {name: "" for name in inspect.signature(main).parameters}
    result = main(**empty_overrides)
style_request_json = result["style_request_json"]
json.loads(style_request_json)
sys.stdout.write(style_request_json)
"""


def _load_oracle_payload(source: Path) -> dict[str, object]:
    source = Path(source).resolve(strict=True)
    completed = subprocess.run(
        [sys.executable, "-I", "-c", _ORACLE_RUNNER, str(source)],
        check=False,
        capture_output=True,
        cwd=source.parent,
        encoding="utf-8",
        timeout=30,
    )
    if completed.returncode != 0:
        detail = completed.stderr.strip() or "no stderr output"
        raise RuntimeError(
            f"Dify style oracle failed with exit code "
            f"{completed.returncode}: {detail}"
        )
    payload = json.loads(completed.stdout)
    if not isinstance(payload, dict):
        raise TypeError("Dify style oracle payload must be a JSON object")
    return payload


def _typed_registry_from_payload(payload: dict[str, object]) -> StyleRegistry:
    oracle_registry = payload.get("registry")
    if not isinstance(oracle_registry, dict):
        raise TypeError("Dify style oracle payload is missing registry")

    migrated: dict[str, object] = {
        field: oracle_registry[field] for field in TYPED_ORACLE_FIELDS
    }
    migrated["font_families"] = FONT_FAMILIES
    migrated["style_id_fields"] = payload.get("style_id_fields")
    migrated["public_output_fields"] = payload.get("public_output_fields")
    migrated["raw_compatibility"] = {
        key: value
        for key, value in oracle_registry.items()
        if key not in TYPED_ORACLE_FIELDS
    }
    return StyleRegistry.model_validate(migrated)


def migrate_style_registry(source: Path, destination: Path) -> StyleRegistry:
    """Generate a stable typed asset from Dify code node 1773631151001."""

    registry = _typed_registry_from_payload(_load_oracle_payload(source))
    serialized = json.dumps(
        registry.model_dump(mode="json"),
        ensure_ascii=False,
        indent=2,
    ) + "\n"
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(serialized.encode("utf-8"))
    return registry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Migrate the extracted Dify style registration oracle."
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    arguments = parser.parse_args(argv)
    migrate_style_registry(arguments.source, arguments.destination)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
