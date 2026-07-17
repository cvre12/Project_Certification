import sqlite3
from collections.abc import Sequence
from pathlib import Path

from project_report.names.models import NameCandidate
from project_report.names.normalize import normalize_full_name
from project_report.names.repository import NameRepository


SCHEMA = """
CREATE TABLE IF NOT EXISTS used_names (
  normalized_full_name TEXT PRIMARY KEY,
  first_name TEXT NOT NULL,
  last_name TEXT NOT NULL,
  task_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('reserved', 'committed'))
);
"""


class SqliteNameRepository(NameRepository):
    """SQLite implementation of the name reservation boundary."""

    def __init__(self, database_path: Path | str) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(SCHEMA)

    def reserve(self, task_id: str, candidates: Sequence[NameCandidate]) -> None:
        if not task_id:
            raise ValueError("task_id is required")
        rows = [
            (
                normalize_full_name(candidate.full_name),
                candidate.first_name,
                candidate.last_name,
                task_id,
                "reserved",
            )
            for candidate in candidates
        ]
        try:
            with self._connect() as connection:
                existing = connection.execute(
                    """
                    SELECT normalized_full_name, first_name, last_name, status
                    FROM used_names
                    WHERE task_id = ?
                    ORDER BY normalized_full_name
                    """,
                    (task_id,),
                ).fetchall()
                if existing:
                    requested = sorted(
                        (normalized, first, last, "reserved")
                        for normalized, first, last, _, _ in rows
                    )
                    if existing == requested:
                        return
                    raise ValueError(
                        "task already has a different or committed name reservation"
                    )
                connection.executemany(
                    """
                    INSERT INTO used_names (
                      normalized_full_name,
                      first_name,
                      last_name,
                      task_id,
                      status
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    rows,
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError("name is unavailable") from exc

    def commit(self, task_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE used_names
                SET status = 'committed'
                WHERE task_id = ? AND status = 'reserved'
                """,
                (task_id,),
            )

    def release(self, task_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                DELETE FROM used_names
                WHERE task_id = ? AND status = 'reserved'
                """,
                (task_id,),
            )

    def is_unavailable(self, full_name: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT 1
                FROM used_names
                WHERE normalized_full_name = ?
                LIMIT 1
                """,
                (normalize_full_name(full_name),),
            ).fetchone()
        return row is not None

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database_path)
