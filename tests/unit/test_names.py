from pathlib import Path

import pytest

import project_report.names.similarity as similarity
from project_report.names.models import NameCandidate
from project_report.names.normalize import normalize_full_name
from project_report.names.similarity import (
    DIFY_FORBIDDEN_FIRST_NAMES,
    EXAMPLE_NAME_EXCLUSIONS,
    assert_name_candidates_allowed,
)


def test_normalizes_case_accents_and_spacing_for_repository_keys() -> None:
    assert normalize_full_name("  Iri\u0301s   O'Neil-Santos  ") == "irís o'neil-santos"


def test_rejects_duplicate_first_last_and_full_names_in_current_team() -> None:
    candidates = [
        NameCandidate(first_name="Elian", last_name="Voss"),
        NameCandidate(first_name="Elian", last_name="Vale"),
    ]

    with pytest.raises(ValueError, match="first name"):
        assert_name_candidates_allowed(candidates)

    with pytest.raises(ValueError, match="last name"):
        assert_name_candidates_allowed(
            [
                NameCandidate(first_name="Mira", last_name="Voss"),
                NameCandidate(first_name="Nolan", last_name="Voss"),
            ]
        )

    with pytest.raises(ValueError, match="full name"):
        assert_name_candidates_allowed(
            [
                NameCandidate(first_name="Mira", last_name="Voss"),
                NameCandidate(first_name="mira", last_name="voss"),
            ]
        )


def test_rejects_canonically_equivalent_candidate_first_names() -> None:
    with pytest.raises(ValueError, match="duplicate first name"):
        assert_name_candidates_allowed(
            [
                NameCandidate(first_name="Jos\u00e9", last_name="Voss"),
                NameCandidate(first_name="Jose\u0301", last_name="Quinn"),
            ]
        )


def test_rejects_canonically_equivalent_candidate_last_names() -> None:
    with pytest.raises(ValueError, match="duplicate last name"):
        assert_name_candidates_allowed(
            [
                NameCandidate(first_name="Elian", last_name="Garc\u00eda"),
                NameCandidate(first_name="Priya", last_name="Garci\u0301a"),
            ]
        )


def test_rejects_highly_similar_current_team_spellings() -> None:
    with pytest.raises(ValueError, match="similar"):
        assert_name_candidates_allowed(
            [
                NameCandidate(first_name="Elian", last_name="Voss"),
                NameCandidate(first_name="Elianx", last_name="Vossley"),
            ],
            similarity_threshold=88,
        )


@pytest.mark.parametrize("first_name", sorted(DIFY_FORBIDDEN_FIRST_NAMES)[:3])
def test_rejects_dify_forbidden_first_names(first_name: str) -> None:
    with pytest.raises(ValueError, match="forbidden first name"):
        assert_name_candidates_allowed(
            [NameCandidate(first_name=first_name, last_name="Voss")]
        )


@pytest.mark.parametrize("full_name", sorted(EXAMPLE_NAME_EXCLUSIONS)[:3])
def test_rejects_example_name_exclusions(full_name: str) -> None:
    first_name, last_name = full_name.split(" ", 1)

    with pytest.raises(ValueError, match="example name"):
        assert_name_candidates_allowed(
            [NameCandidate(first_name=first_name, last_name=last_name)]
        )


def test_fictional_name_prompt_contains_dify_and_example_exclusions() -> None:
    prompt = Path("assets/prompts/tasks/fictional-name-candidates.md").read_text(
        encoding="utf-8"
    )

    for first_name in DIFY_FORBIDDEN_FIRST_NAMES:
        assert first_name in prompt
    for full_name in EXAMPLE_NAME_EXCLUSIONS:
        assert full_name in prompt


def test_similarity_uses_rapidfuzz_without_silent_fallback() -> None:
    assert similarity.fuzz.ratio("Elian", "Elian") == 100
    assert not hasattr(similarity, "SequenceMatcher")
