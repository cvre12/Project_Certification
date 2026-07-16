from abc import ABC, abstractmethod
from collections.abc import Sequence

from project_report.names.models import NameCandidate


class NameRepository(ABC):
    """Persistence boundary for name reservation backends."""

    @abstractmethod
    def reserve(self, task_id: str, candidates: Sequence[NameCandidate]) -> None:
        """Reserve candidate names for a running task."""

    @abstractmethod
    def commit(self, task_id: str) -> None:
        """Mark a task's reserved names as permanently used."""

    @abstractmethod
    def release(self, task_id: str) -> None:
        """Release names reserved by a failed task."""

    @abstractmethod
    def is_unavailable(self, full_name: str) -> bool:
        """Return whether a normalized name is reserved or committed."""
