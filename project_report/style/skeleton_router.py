from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from project_report.errors import UnknownSkeletonError


def resolve_skeleton(skeleton: str, registry: Mapping[str, Path]) -> Path:
    """Resolve an exact skeleton key without any implicit fallback."""

    try:
        return registry[skeleton]
    except KeyError as error:
        raise UnknownSkeletonError(
            f"No skeleton is registered for {skeleton!r}"
        ) from error
