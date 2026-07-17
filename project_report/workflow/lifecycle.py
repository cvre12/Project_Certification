from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from project_report.errors import FrozenStateViolation
from project_report.typst.compiler import sha256_file


class WorkflowError(RuntimeError):
    """Base class for workflow failures with explicit lifecycle semantics."""


class PermanentWorkflowError(WorkflowError):
    """A failure that makes the task unusable and releases reserved names."""


class RecoverableWorkflowError(WorkflowError):
    """A retryable compile failure that retains reservation and diagnostics."""


@dataclass(slots=True)
class FrozenArtifactLifecycle:
    """Track immutable artifact files and verify that later stages did not edit them."""

    _hashes: dict[str, tuple[Path, str]] = field(default_factory=dict, init=False)

    @property
    def hashes(self) -> Mapping[str, str]:
        return MappingProxyType(
            {name: digest for name, (_, digest) in self._hashes.items()}
        )

    def track_file(self, name: str, path: Path) -> None:
        target = Path(path)
        if not name:
            raise ValueError("frozen artifact name is required")
        if name in self._hashes:
            raise ValueError(f"frozen artifact is already tracked: {name}")
        if not target.is_file():
            raise FileNotFoundError(f"frozen artifact does not exist: {target}")
        self._hashes[name] = (target, sha256_file(target))

    def verify(self) -> None:
        changed: list[str] = []
        for name, (path, expected) in self._hashes.items():
            observed = sha256_file(path) if path.is_file() else None
            if observed != expected:
                changed.append(name)
        if changed:
            raise FrozenStateViolation(
                "workflow observed changed frozen artifacts: "
                + ", ".join(sorted(changed))
            )


__all__ = [
    "FrozenArtifactLifecycle",
    "PermanentWorkflowError",
    "RecoverableWorkflowError",
    "WorkflowError",
]
