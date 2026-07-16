from dataclasses import dataclass
import os
from pathlib import Path
from typing import Any, Mapping
from uuid import uuid4

from pydantic import BaseModel

from project_report.config import RuntimeConfig
from project_report.models.state import RunManifest, canonical_json_bytes


def _publish_no_clobber(source: Path, target: Path) -> None:
    os.link(source, target)


@dataclass(frozen=True, slots=True)
class ArtifactStore:
    """Immutable task-local artifact persistence below RuntimeConfig.runs_root."""

    config: RuntimeConfig
    manifest: RunManifest

    @classmethod
    def create(cls, config: RuntimeConfig, manifest: RunManifest) -> "ArtifactStore":
        store = cls(config=config, manifest=manifest)
        store.run_root.mkdir(parents=True, exist_ok=True)
        store.write_json("input/request.json", manifest.request)
        store.write_json("word_budget/budget.json", manifest.word_budget)
        store.write_json("manifest.json", manifest)
        return store

    @property
    def run_root(self) -> Path:
        configured_root = self.config.runs_root.resolve()
        resolved_run = (self.config.runs_root / self.manifest.task_id).resolve()
        try:
            resolved_run.relative_to(configured_root)
        except ValueError as error:
            raise ValueError("run path must stay within the configured runs root") from error
        return resolved_run

    @property
    def manifest_path(self) -> Path:
        return self.run_root / "manifest.json"

    def artifact_path(self, relative_path: str | Path) -> Path:
        relative = Path(relative_path)
        if relative.is_absolute():
            raise ValueError("artifact path must stay within the run root")
        root = self.run_root.resolve()
        target = (root / relative).resolve()
        try:
            target.relative_to(root)
            target.relative_to(self.config.runs_root.resolve())
        except ValueError as error:
            raise ValueError("artifact path must stay within the run root") from error
        if target == root:
            raise ValueError("artifact path must name a file within the run root")
        return target

    def write_json(
        self,
        relative_path: str | Path,
        value: BaseModel | Mapping[str, Any],
    ) -> Path:
        target = self.artifact_path(relative_path)
        content = canonical_json_bytes(value)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.{uuid4().hex}.tmp")
        try:
            with temporary.open("xb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                _publish_no_clobber(temporary, target)
            except FileExistsError as error:
                if target.is_file() and target.read_bytes() == content:
                    return target
                raise FileExistsError(
                    f"refusing to overwrite frozen artifact: {target}"
                ) from error
        finally:
            temporary.unlink(missing_ok=True)
        return target
