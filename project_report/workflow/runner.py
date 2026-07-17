from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, TypeAlias

from pydantic import BaseModel

from project_report.models.input import ReportRequest, WordBudget
from project_report.models.state import RunManifest
from project_report.names.models import NameCandidate
from project_report.names.repository import NameRepository
from project_report.workflow.artifacts import ArtifactStore
from project_report.workflow.lifecycle import (
    FrozenArtifactLifecycle,
    PermanentWorkflowError,
    RecoverableWorkflowError,
)
from project_report.workflow.state_machine import WorkflowStateMachine


FrozenArtifact: TypeAlias = BaseModel | Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class WorkflowResult:
    pdf_path: Path
    task_id: str
    state_history: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TeamStageResult:
    artifact: FrozenArtifact
    reserved_names: tuple[NameCandidate, ...]


@dataclass(frozen=True, slots=True)
class CompileWorkflowContext:
    task_id: str
    run_root: Path
    source_path: Path
    manifest: RunManifest
    artifact_store: ArtifactStore
    frozen_hashes: Mapping[str, str]


class WorkflowServices(Protocol):
    artifact_store_factory: Callable[[RunManifest], ArtifactStore]
    name_repository: NameRepository
    validate_input: Callable[[ReportRequest], None]
    allocate_word_budget: Callable[[int], WordBudget]
    build_paper_facts: Callable[[ReportRequest, ArtifactStore], FrozenArtifact]
    build_business_context: Callable[[ReportRequest, FrozenArtifact], FrozenArtifact]
    build_team: Callable[
        [ReportRequest, FrozenArtifact, FrozenArtifact, int], TeamStageResult
    ]
    select_writing_strategy: Callable[[int], FrozenArtifact]
    generate_report: Callable[
        [
            ReportRequest,
            WordBudget,
            FrozenArtifact,
            FrozenArtifact,
            FrozenArtifact,
            FrozenArtifact,
        ],
        FrozenArtifact,
    ]
    select_visual_style: Callable[[int], FrozenArtifact]
    build_typst: Callable[[FrozenArtifact, FrozenArtifact, Path], Path]
    compile_and_repair: Callable[
        [CompileWorkflowContext, Callable[[], None]], Path
    ]
    validate_pdf: Callable[
        [
            Path,
            ReportRequest,
            FrozenArtifact,
            FrozenArtifact,
            FrozenArtifact,
            WordBudget,
        ],
        object,
    ]
    master_seed: int
    task_id_factory: Callable[[], str]


@dataclass(frozen=True)
class WorkflowServiceContainer:
    """Typed dependency container; real runtime wiring is supplied by a factory."""

    artifact_store_factory: Callable[[RunManifest], ArtifactStore]
    name_repository: NameRepository
    validate_input: Callable[[ReportRequest], None]
    allocate_word_budget: Callable[[int], WordBudget]
    build_paper_facts: Callable[[ReportRequest, ArtifactStore], FrozenArtifact]
    build_business_context: Callable[[ReportRequest, FrozenArtifact], FrozenArtifact]
    build_team: Callable[
        [ReportRequest, FrozenArtifact, FrozenArtifact, int], TeamStageResult
    ]
    select_writing_strategy: Callable[[int], FrozenArtifact]
    generate_report: Callable[
        [
            ReportRequest,
            WordBudget,
            FrozenArtifact,
            FrozenArtifact,
            FrozenArtifact,
            FrozenArtifact,
        ],
        FrozenArtifact,
    ]
    select_visual_style: Callable[[int], FrozenArtifact]
    build_typst: Callable[[FrozenArtifact, FrozenArtifact, Path], Path]
    compile_and_repair: Callable[
        [CompileWorkflowContext, Callable[[], None]], Path
    ]
    validate_pdf: Callable[
        [
            Path,
            ReportRequest,
            FrozenArtifact,
            FrozenArtifact,
            FrozenArtifact,
            WordBudget,
        ],
        object,
    ]
    master_seed: int
    task_id_factory: Callable[[], str]


def _freeze(
    store: ArtifactStore,
    lifecycle: FrozenArtifactLifecycle,
    name: str,
    relative_path: str,
    value: FrozenArtifact,
) -> Path:
    path = store.write_json(relative_path, value)
    lifecycle.track_file(name, path)
    return path


def _require_valid_pdf(path: Path, validation: object) -> None:
    if path.suffix.lower() != ".pdf" or not path.is_file():
        raise ValueError("workflow compiler must produce one existing PDF file")
    if validation is False or getattr(validation, "is_valid", True) is False:
        codes = getattr(validation, "error_codes", ())
        suffix = f": {', '.join(codes)}" if codes else ""
        raise ValueError(f"compiled PDF failed validation{suffix}")


def _require_within_run(path: Path, run_root: Path, artifact_kind: str) -> Path:
    resolved = Path(path).resolve()
    try:
        resolved.relative_to(Path(run_root).resolve())
    except ValueError as error:
        raise ValueError(
            f"{artifact_kind} must stay within the task-local run root"
        ) from error
    return resolved


def run_workflow(
    request: ReportRequest,
    services: WorkflowServices,
) -> WorkflowResult:
    """Run one frozen report workflow through validated PDF delivery."""

    state = WorkflowStateMachine()
    lifecycle = FrozenArtifactLifecycle()
    reservation_active = False
    task_id = services.task_id_factory()
    try:
        services.validate_input(request)
        state.move("input_validated")

        budget = services.allocate_word_budget(request.total_words)
        state.move("word_budget_frozen")
        manifest = RunManifest.create(
            request,
            budget,
            services.master_seed,
            task_id=task_id,
        )
        store = services.artifact_store_factory(manifest)
        for name, relative in (
            ("input", "input/request.json"),
            ("word_budget", "word_budget/budget.json"),
            ("manifest", "manifest.json"),
        ):
            lifecycle.track_file(name, store.artifact_path(relative))

        facts = services.build_paper_facts(request, store)
        _freeze(store, lifecycle, "paper_facts", "paper/technical-facts.json", facts)
        state.move("paper_facts_frozen")

        business = services.build_business_context(request, facts)
        _freeze(store, lifecycle, "business_context", "business/context.json", business)
        state.move("business_context_frozen")

        team_result = services.build_team(
            request,
            business,
            facts,
            manifest.channel_seeds["team_size"],
        )
        services.name_repository.reserve(task_id, team_result.reserved_names)
        reservation_active = True
        team = team_result.artifact
        _freeze(store, lifecycle, "team", "team/composition.json", team)
        state.move("team_frozen")

        writing = services.select_writing_strategy(
            manifest.channel_seeds["writing_strategy"]
        )
        _freeze(
            store,
            lifecycle,
            "writing_strategy",
            "writing_strategy/selection.json",
            writing,
        )
        state.move("writing_strategy_frozen")

        report = services.generate_report(
            request,
            budget,
            facts,
            business,
            team,
            writing,
        )
        _freeze(store, lifecycle, "report_content", "report/report.json", report)
        state.move("report_content_frozen")

        style = services.select_visual_style(
            manifest.channel_seeds["style_selection"]
        )
        _freeze(store, lifecycle, "visual_style", "style/visual-style.json", style)
        state.move("visual_style_frozen")
        lifecycle.verify()

        source_path = _require_within_run(
            Path(services.build_typst(report, style, store.run_root)),
            store.run_root,
            "Typst source",
        )
        if not source_path.is_file():
            raise ValueError("Typst builder must produce an existing source file")
        state.move("typ_generated")
        lifecycle.verify()

        state.move("compiling")
        compile_context = CompileWorkflowContext(
            task_id=task_id,
            run_root=store.run_root,
            source_path=source_path,
            manifest=manifest,
            artifact_store=store,
            frozen_hashes=lifecycle.hashes,
        )
        pdf_path = _require_within_run(
            Path(services.compile_and_repair(compile_context, state.mark_repairing)),
            store.run_root,
            "compiled PDF",
        )
        lifecycle.verify()

        validation = services.validate_pdf(
            pdf_path,
            request,
            report,
            style,
            writing,
            budget,
        )
        lifecycle.verify()
        _require_valid_pdf(pdf_path, validation)
        state.move("pdf_validated")

        services.name_repository.commit(task_id)
        reservation_active = False
        state.move("completed")
        return WorkflowResult(
            pdf_path=pdf_path,
            task_id=task_id,
            state_history=state.history,
        )
    except RecoverableWorkflowError as error:
        try:
            lifecycle.verify()
        except Exception as frozen_error:
            if reservation_active:
                try:
                    services.name_repository.release(task_id)
                except Exception as release_error:
                    raise PermanentWorkflowError(
                        f"{frozen_error}; additionally failed to release "
                        f"reserved names: {release_error}"
                    ) from error
            raise PermanentWorkflowError(str(frozen_error)) from error
        raise
    except Exception as error:
        if reservation_active:
            try:
                services.name_repository.release(task_id)
            except Exception as release_error:
                raise PermanentWorkflowError(
                    f"{error}; additionally failed to release reserved names: {release_error}"
                ) from error
        if isinstance(error, PermanentWorkflowError):
            raise
        raise PermanentWorkflowError(str(error)) from error


__all__ = [
    "CompileWorkflowContext",
    "TeamStageResult",
    "WorkflowResult",
    "WorkflowServiceContainer",
    "WorkflowServices",
    "run_workflow",
]
