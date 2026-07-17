from __future__ import annotations

from pathlib import Path

import pytest

from project_report.workflow.lifecycle import FrozenArtifactLifecycle
from project_report.workflow.state_machine import (
    WorkflowStateError,
    WorkflowStateMachine,
)


def test_state_machine_enforces_the_frozen_order() -> None:
    state = WorkflowStateMachine()

    state.move("input_validated")

    with pytest.raises(WorkflowStateError, match="word_budget_frozen"):
        state.move("paper_facts_frozen")


def test_state_machine_allows_repair_only_between_compile_and_validation() -> None:
    state = WorkflowStateMachine()
    for name in (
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
    ):
        state.move(name)

    assert state.history[-3:] == ("repairing", "pdf_validated", "completed")


def test_frozen_lifecycle_detects_direct_artifact_mutation(tmp_path: Path) -> None:
    path = tmp_path / "style.json"
    path.write_text('{"style":"frozen"}', encoding="utf-8")
    lifecycle = FrozenArtifactLifecycle()
    lifecycle.track_file("visual_style", path)

    path.write_text('{"style":"changed"}', encoding="utf-8")

    with pytest.raises(RuntimeError, match="visual_style"):
        lifecycle.verify()
