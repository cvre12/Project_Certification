from pathlib import Path

import pytest

from project_report.errors import UnknownSkeletonError
from project_report.style.skeleton_router import resolve_skeleton


def sample_skeleton_registry() -> dict[str, Path]:
    return {
        "academic_journal": Path("academic_journal.typ"),
        "technical_whitepaper": Path("technical_whitepaper.typ"),
    }


def test_known_skeleton_resolves_exact_registered_path() -> None:
    registry = sample_skeleton_registry()

    assert resolve_skeleton("academic_journal", registry) == registry["academic_journal"]


def test_unknown_skeleton_raises_instead_of_falling_back() -> None:
    with pytest.raises(UnknownSkeletonError, match="invalid_skeleton"):
        resolve_skeleton("invalid_skeleton", registry=sample_skeleton_registry())


def test_blank_skeleton_is_also_unknown() -> None:
    with pytest.raises(UnknownSkeletonError):
        resolve_skeleton("", registry=sample_skeleton_registry())
