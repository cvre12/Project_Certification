from __future__ import annotations

from dataclasses import fields
import json
from pathlib import Path
import sys
from types import ModuleType
from typing import Callable

import pytest

REPO_ROOT = Path(__file__).parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from project_report.config import RuntimeConfig
from project_report.models.input import ReportRequest, WordBudget
from project_report.names.models import NameCandidate
from project_report.workflow.artifacts import ArtifactStore
from project_report.workflow.lifecycle import (
    PermanentWorkflowError,
    RecoverableWorkflowError,
)
from project_report.workflow.runner import (
    TeamStageResult,
    WorkflowResult,
    WorkflowServiceContainer,
    run_workflow,
)
from scripts.run_report import main


class FakeNameRepository:
    def __init__(self) -> None:
        self._statuses: dict[str, str] = {}

    def reserve(self, task_id: str, candidates) -> None:
        assert tuple(candidates)
        self._statuses[task_id] = "reserved"

    def commit(self, task_id: str) -> None:
        self._statuses[task_id] = "committed"

    def release(self, task_id: str) -> None:
        self._statuses.pop(task_id, None)

    def is_unavailable(self, full_name: str) -> bool:
        return False

    def statuses(self, task_id: str) -> set[str]:
        status = self._statuses.get(task_id)
        return {status} if status else set()


def _request(tmp_path: Path) -> ReportRequest:
    paper = tmp_path / "paper.pdf"
    paper.write_bytes(b"%PDF-test")
    return ReportRequest(
        name="Morgan Reed",
        organization="Northbridge Systems",
        position="Project Lead",
        work_content="Coordinates validation activities.",
        team_position=1,
        total_words=100,
        pdf_path=paper,
    )


def _budget(total: int) -> WordBudget:
    return WordBudget(
        total=total,
        executive_summary=10,
        background_goals=30,
        team=8,
        technical_solution=27,
        outcomes=17,
        conclusion=8,
    )


def _services(
    tmp_path: Path,
    *,
    compile_action: Callable[..., Path] | None = None,
    report_action: Callable[..., object] | None = None,
) -> tuple[WorkflowServiceContainer, FakeNameRepository]:
    events: list[str] = []
    names = FakeNameRepository()
    config = RuntimeConfig(
        skill_root=tmp_path,
        source_dify_yaml=tmp_path / "source.yml",
        typst_executable=tmp_path / "typst.exe",
    )

    def create_store(manifest):
        return ArtifactStore.create(config, manifest)

    def build_typst(report, style, run_root):
        events.append("typst")
        source = run_root / "typst" / "report.typ"
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text("= Frozen report", encoding="utf-8")
        return source

    def compile_typst(context, mark_repairing):
        events.append("compile")
        if compile_action is not None:
            return compile_action(context, mark_repairing)
        output = context.run_root / "report.pdf"
        output.write_bytes(b"%PDF-validated")
        return output

    services = WorkflowServiceContainer(
        artifact_store_factory=create_store,
        name_repository=names,
        validate_input=lambda request: events.append("input"),
        allocate_word_budget=lambda total: _budget(total),
        build_paper_facts=lambda request, store: {"facts": ["frozen"]},
        build_business_context=lambda request, facts: {
            "organization": request.organization,
            "kind": "corporate",
        },
        build_team=lambda request, business, facts, seed: TeamStageResult(
            artifact={"members": [request.name, "Avery Stone"]},
            reserved_names=(NameCandidate(first_name="Avery", last_name="Stone"),),
        ),
        select_writing_strategy=lambda seed: {"strategy": "frozen"},
        generate_report=report_action
        or (lambda request, budget, facts, business, team, writing: {
            "title": "Frozen report",
            "sections": [],
        }),
        select_visual_style=lambda seed: (
            events.append("style") or {"style_id": "frozen-style", "skeleton": "report"}
        ),
        build_typst=build_typst,
        compile_and_repair=compile_typst,
        validate_pdf=lambda path, request, report, style, writing, budget: (
            events.append("pdf") or True
        ),
        master_seed=41,
        task_id_factory=lambda: "task-1",
    )
    object.__setattr__(services, "test_events", events)
    return services, names


def test_workflow_freezes_style_before_typst_compile(tmp_path: Path) -> None:
    services, _ = _services(tmp_path)

    result = run_workflow(_request(tmp_path), services)

    assert result.state_history.index("visual_style_frozen") < result.state_history.index(
        "typ_generated"
    )
    assert result.state_history.index("typ_generated") < result.state_history.index(
        "compiling"
    )
    assert services.test_events.index("style") < services.test_events.index("typst")


def test_success_commits_names_and_returns_only_pdf_result(tmp_path: Path) -> None:
    services, names = _services(tmp_path)

    result = run_workflow(_request(tmp_path), services)

    assert tuple(field.name for field in fields(WorkflowResult)) == (
        "pdf_path",
        "task_id",
        "state_history",
    )
    assert result.pdf_path == (tmp_path / ".runs" / "task-1" / "report.pdf").resolve()
    assert names.statuses(result.task_id) == {"committed"}
    assert result.state_history[-2:] == ("pdf_validated", "completed")


def test_permanent_post_reservation_failure_releases_names(tmp_path: Path) -> None:
    def fail_report(*args):
        raise ValueError("invalid report candidate")

    services, names = _services(tmp_path, report_action=fail_report)

    with pytest.raises(PermanentWorkflowError, match="invalid report candidate"):
        run_workflow(_request(tmp_path), services)

    assert names.statuses("task-1") == set()


def test_recoverable_compile_failure_retains_reservation_and_diagnostics(
    tmp_path: Path,
) -> None:
    def fail_compile(context, mark_repairing):
        mark_repairing()
        diagnostic = context.run_root / "compile-audit" / "attempt-001.json"
        diagnostic.parent.mkdir(parents=True, exist_ok=True)
        diagnostic.write_text('{"error":"temporary"}', encoding="utf-8")
        raise RecoverableWorkflowError("Typst compilation can be retried")

    services, names = _services(tmp_path, compile_action=fail_compile)

    with pytest.raises(RecoverableWorkflowError, match="retried"):
        run_workflow(_request(tmp_path), services)

    assert names.statuses("task-1") == {"reserved"}
    assert (
        tmp_path / ".runs" / "task-1" / "compile-audit" / "attempt-001.json"
    ).is_file()


def test_compile_repair_cannot_mutate_frozen_style(tmp_path: Path) -> None:
    def mutate_style(context, mark_repairing):
        mark_repairing()
        context.run_root.joinpath("style", "visual-style.json").write_text(
            '{"style_id":"changed"}', encoding="utf-8"
        )
        output = context.run_root / "report.pdf"
        output.write_bytes(b"%PDF-damaged")
        return output

    services, names = _services(tmp_path, compile_action=mutate_style)

    with pytest.raises(PermanentWorkflowError, match="visual_style"):
        run_workflow(_request(tmp_path), services)

    assert names.statuses("task-1") == set()


def test_recoverable_compile_failure_becomes_permanent_after_frozen_mutation(
    tmp_path: Path,
) -> None:
    def mutate_then_fail(context, mark_repairing):
        mark_repairing()
        context.run_root.joinpath("report", "report.json").write_text(
            '{"title":"changed"}', encoding="utf-8"
        )
        raise RecoverableWorkflowError("retry requested")

    services, names = _services(tmp_path, compile_action=mutate_then_fail)

    with pytest.raises(PermanentWorkflowError, match="report_content"):
        run_workflow(_request(tmp_path), services)

    assert names.statuses("task-1") == set()


def test_cli_success_prints_only_the_validated_pdf_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    request = _request(tmp_path)
    request_path = tmp_path / "request.json"
    request_path.write_text(
        json.dumps(request.model_dump(mode="json")), encoding="utf-8"
    )
    services, _ = _services(tmp_path)
    runtime = ModuleType("fake_workflow_runtime")
    runtime.create_services = lambda: services
    monkeypatch.setitem(sys.modules, runtime.__name__, runtime)

    exit_code = main(
        [
            "--request-json",
            str(request_path),
            "--service-factory",
            "fake_workflow_runtime:create_services",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.out == f"{tmp_path / '.runs' / 'task-1' / 'report.pdf'}\n"
    assert captured.err == ""


def test_cli_without_explicit_factory_uses_default_runtime_and_reports_missing_model_client(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    request_path = tmp_path / "request.json"
    request_path.write_text(
        json.dumps(_request(tmp_path).model_dump(mode="json")), encoding="utf-8"
    )
    monkeypatch.delenv("PROJECT_REPORT_SERVICE_FACTORY", raising=False)
    monkeypatch.delenv("PROJECT_REPORT_SECTION_MODEL_FACTORY", raising=False)

    exit_code = main(["--request-json", str(request_path)])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert captured.out == ""
    assert "PROJECT_REPORT_SECTION_MODEL_FACTORY" in captured.err
