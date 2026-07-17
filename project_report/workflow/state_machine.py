from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


WorkflowState = Literal[
    "input_validated",
    "word_budget_frozen",
    "paper_facts_frozen",
    "business_context_frozen",
    "team_frozen",
    "writing_strategy_frozen",
    "report_content_frozen",
    "visual_style_frozen",
    "typ_generated",
    "compiling",
    "repairing",
    "pdf_validated",
    "completed",
]

_BEFORE_COMPILE: tuple[WorkflowState, ...] = (
    "input_validated",
    "word_budget_frozen",
    "paper_facts_frozen",
    "business_context_frozen",
    "team_frozen",
    "writing_strategy_frozen",
    "report_content_frozen",
    "visual_style_frozen",
    "typ_generated",
    "compiling",
)


class WorkflowStateError(RuntimeError):
    """Raised when orchestration attempts an out-of-order transition."""


@dataclass(slots=True)
class WorkflowStateMachine:
    """Small fail-closed state machine for the frozen report workflow."""

    _history: list[WorkflowState] = field(default_factory=list, init=False)

    @property
    def history(self) -> tuple[WorkflowState, ...]:
        return tuple(self._history)

    @property
    def current(self) -> WorkflowState | None:
        return self._history[-1] if self._history else None

    def move(self, state: WorkflowState) -> None:
        expected = self._expected_next()
        if state not in expected:
            expected_text = " or ".join(expected)
            raise WorkflowStateError(
                f"workflow state must advance to {expected_text}; got {state}"
            )
        self._history.append(state)

    def mark_repairing(self) -> None:
        """Record the optional repair branch once, when compilation enters it."""

        if self.current == "repairing":
            return
        self.move("repairing")

    def _expected_next(self) -> tuple[WorkflowState, ...]:
        index = len(self._history)
        if index < len(_BEFORE_COMPILE):
            return (_BEFORE_COMPILE[index],)
        if self.current == "compiling":
            return ("repairing", "pdf_validated")
        if self.current == "repairing":
            return ("pdf_validated",)
        if self.current == "pdf_validated":
            return ("completed",)
        return ()


__all__ = ["WorkflowState", "WorkflowStateError", "WorkflowStateMachine"]
