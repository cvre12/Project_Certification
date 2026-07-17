from pathlib import Path

import pytest

from project_report.names.models import NameCandidate
from project_report.names.sqlite_repository import SqliteNameRepository


@pytest.fixture()
def repo(tmp_path: Path) -> SqliteNameRepository:
    return SqliteNameRepository(tmp_path / "names.sqlite3")


def test_reserved_name_is_unavailable_to_another_task(
    repo: SqliteNameRepository,
) -> None:
    repo.reserve("task-a", [NameCandidate(first_name="Elian", last_name="Voss")])

    assert repo.is_unavailable("Elian Voss") is True


def test_failed_task_releases_reserved_names(repo: SqliteNameRepository) -> None:
    repo.reserve("task-a", [NameCandidate(first_name="Elian", last_name="Voss")])
    repo.release("task-a")

    assert repo.is_unavailable("Elian Voss") is False


def test_committed_names_remain_unavailable_after_release(
    repo: SqliteNameRepository,
) -> None:
    repo.reserve("task-a", [NameCandidate(first_name="Elian", last_name="Voss")])
    repo.commit("task-a")
    repo.release("task-a")

    assert repo.is_unavailable("elian voss") is True


def test_reserve_rejects_unavailable_name_without_partial_insert(
    repo: SqliteNameRepository,
) -> None:
    repo.reserve("task-a", [NameCandidate(first_name="Elian", last_name="Voss")])

    with pytest.raises(ValueError, match="unavailable"):
        repo.reserve(
            "task-b",
            [
                NameCandidate(first_name="Mira", last_name="Vale"),
                NameCandidate(first_name="Elian", last_name="Voss"),
            ],
        )

    assert repo.is_unavailable("Mira Vale") is False
    assert repo.is_unavailable("Elian Voss") is True


def test_same_task_can_retry_the_exact_reserved_names(
    repo: SqliteNameRepository,
) -> None:
    candidates = [
        NameCandidate(first_name="Elian", last_name="Voss"),
        NameCandidate(first_name="Mira", last_name="Vale"),
    ]
    repo.reserve("task-a", candidates)

    repo.reserve("task-a", candidates)
    repo.commit("task-a")

    assert repo.is_unavailable("Elian Voss") is True
    assert repo.is_unavailable("Mira Vale") is True
