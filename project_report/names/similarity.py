from collections.abc import Sequence

from rapidfuzz import fuzz

from project_report.names.models import NameCandidate
from project_report.names.normalize import normalize_full_name, normalize_name_part


DIFY_FORBIDDEN_FIRST_NAMES = frozenset(
    {
        "John",
        "Jane",
        "Alex",
        "Chris",
        "Michael",
        "Sarah",
    }
)
EXAMPLE_NAME_EXCLUSIONS = frozenset(
    {
        "Avery North",
        "Jordan Blake",
        "Taylor Quinn",
    }
)
DEFAULT_SIMILARITY_THRESHOLD = 90


def assert_name_candidates_allowed(
    candidates: Sequence[NameCandidate],
    *,
    similarity_threshold: int = DEFAULT_SIMILARITY_THRESHOLD,
) -> None:
    """Reject forbidden, duplicate, and highly similar names in a current team."""

    seen_first: set[str] = set()
    seen_last: set[str] = set()
    seen_full: set[str] = set()
    previous: list[NameCandidate] = []

    example_names = {normalize_full_name(name) for name in EXAMPLE_NAME_EXCLUSIONS}
    forbidden_first = {
        normalize_name_part(name) for name in DIFY_FORBIDDEN_FIRST_NAMES
    }

    for candidate in candidates:
        first = normalize_name_part(candidate.first_name)
        last = normalize_name_part(candidate.last_name)
        full = normalize_full_name(candidate.full_name)

        if first in forbidden_first:
            raise ValueError(f"forbidden first name: {candidate.first_name}")
        if full in example_names:
            raise ValueError(f"example name must not be reused: {candidate.full_name}")
        if full in seen_full:
            raise ValueError(f"duplicate full name: {candidate.full_name}")
        if first in seen_first:
            raise ValueError(f"duplicate first name: {candidate.first_name}")
        if last in seen_last:
            raise ValueError(f"duplicate last name: {candidate.last_name}")

        for other in previous:
            ratios = (
                similarity_ratio(full, normalize_full_name(other.full_name)),
                similarity_ratio(first, normalize_name_part(other.first_name)),
                similarity_ratio(last, normalize_name_part(other.last_name)),
            )
            ratio = max(ratios)
            if ratio >= similarity_threshold:
                raise ValueError(
                    f"highly similar names are not allowed: {candidate.full_name}"
                )

        seen_first.add(first)
        seen_last.add(last)
        seen_full.add(full)
        previous.append(candidate)


def similarity_ratio(left: str, right: str) -> float:
    return fuzz.ratio(left, right)
