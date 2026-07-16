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


def _comparison_path(path: Path) -> Path:
    """Normalize Windows extended-length prefixes for containment checks."""

    text = str(path)
    if text.startswith("\\\\?\\UNC\\"):
        text = "\\\\" + text[8:]
    elif text.startswith("\\\\?\\"):
        text = text[4:]
    return Path(text)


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
            _comparison_path(resolved_run).relative_to(
                _comparison_path(configured_root)
            )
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
            comparable_target = _comparison_path(target)
            comparable_target.relative_to(_comparison_path(root))
            comparable_target.relative_to(
                _comparison_path(self.config.runs_root.resolve())
            )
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

    def write_json_batch(
        self,
        artifacts: Mapping[str | Path, BaseModel | Mapping[str, Any]],
    ) -> tuple[Path, ...]:
        """Publish a frozen JSON set with all-or-none rollback semantics."""

        if not artifacts:
            raise ValueError("artifact batch must not be empty")

        prepared: list[tuple[Path, bytes]] = []
        seen_targets: set[Path] = set()
        for relative_path, value in artifacts.items():
            target = self.artifact_path(relative_path)
            if target in seen_targets:
                raise ValueError("artifact batch contains a duplicate target path")
            seen_targets.add(target)
            prepared.append((target, canonical_json_bytes(value)))

        missing: list[tuple[Path, bytes]] = []
        for target, content in prepared:
            if target.exists():
                if target.is_file() and target.read_bytes() == content:
                    continue
                raise FileExistsError(
                    f"refusing to overwrite frozen artifact: {target}"
                )
            missing.append((target, content))

        staged: list[tuple[Path, Path]] = []
        published: list[Path] = []
        try:
            for target, content in missing:
                target.parent.mkdir(parents=True, exist_ok=True)
                temporary = target.with_name(f".{target.name}.{uuid4().hex}.tmp")
                with temporary.open("xb") as handle:
                    handle.write(content)
                    handle.flush()
                    os.fsync(handle.fileno())
                staged.append((temporary, target))

            for temporary, target in staged:
                try:
                    _publish_no_clobber(temporary, target)
                except FileExistsError as error:
                    content = next(
                        item_content
                        for item_target, item_content in missing
                        if item_target == target
                    )
                    if target.is_file() and target.read_bytes() == content:
                        continue
                    raise FileExistsError(
                        f"refusing to overwrite frozen artifact: {target}"
                    ) from error
                published.append(target)
        except BaseException:
            for target in reversed(published):
                target.unlink(missing_ok=True)
            raise
        finally:
            for temporary, _ in staged:
                temporary.unlink(missing_ok=True)

        return tuple(target for target, _ in prepared)
