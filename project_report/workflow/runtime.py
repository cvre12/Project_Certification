from __future__ import annotations

import importlib
import json
import os
import random
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import ModuleType
from typing import Protocol

from project_report.business.context import BusinessContext
from project_report.config import RuntimeConfig
from project_report.input.validate import validate_request
from project_report.models.input import ReportRequest, WordBudget
from project_report.models.state import RunManifest
from project_report.names.models import NameCandidate
from project_report.names.normalize import normalize_full_name, normalize_name_part
from project_report.names.similarity import DEFAULT_SIMILARITY_THRESHOLD, similarity_ratio
from project_report.names.sqlite_repository import SqliteNameRepository
from project_report.nlp.entities import EntityRecognizer, SpacyEntityRecognizer
from project_report.nlp.preflight import verify_nlp_runtime
from project_report.paper.clean import clean_extracted_paper
from project_report.paper.extract import extract_pdf
from project_report.paper.models import TechnicalFacts
from project_report.prompts.registry import get_prompt_spec
from project_report.report.assemble import assemble_report_ir
from project_report.report.generate import generate_section
from project_report.report.humanize import humanize_section
from project_report.report.models import (
    BackgroundGoalsSection,
    ExecutiveSummarySection,
    OutcomesSection,
    ReportIR,
    TechnicalSolutionSection,
)
from project_report.report.validate import (
    ReportValidationContext,
    validate_report_ir,
    validation_context_from_frozen_inputs,
)
from project_report.style.assembler import assemble_style
from project_report.style.models import StyleSpec
from project_report.style.registry import load_style_registry
from project_report.style.selector import select_style
from project_report.team.build import TeamBuildInput, build_team
from project_report.typst.builder import build_typst
from project_report.typst.compiler import compile_typst, sha256_file
from project_report.typst.repair import CompileRepairContext, repair_compile_failure
from project_report.validation.pdf_content import validate_pdf
from project_report.word_budget.allocate import allocate_word_budget
from project_report.workflow.artifacts import ArtifactStore
from project_report.workflow.lifecycle import PermanentWorkflowError, RecoverableWorkflowError
from project_report.workflow.model_services import PaperDistillationClient, distill_paper
from project_report.workflow.runner import (
    CompileWorkflowContext,
    TeamStageResult,
    WorkflowServiceContainer,
)
from project_report.writing_strategy.models import WritingStrategySelection
from project_report.writing_strategy.selector import select_writing_strategy


_FACTORY_ENV = "PROJECT_REPORT_SERVICE_FACTORY"
_SECTION_CLIENT_ENV = "PROJECT_REPORT_SECTION_MODEL_FACTORY"
_PAPER_CLIENT_ENV = "PROJECT_REPORT_PAPER_MODEL_FACTORY"
_HUMANIZER_CLIENT_ENV = "PROJECT_REPORT_HUMANIZER_MODEL_FACTORY"
_SKILL_ROOT_ENV = "PROJECT_REPORT_SKILL_ROOT"
_SOURCE_DIFY_ENV = "PROJECT_REPORT_SOURCE_DIFY_YAML"
_TYPST_ENV = "PROJECT_REPORT_TYPST_EXECUTABLE"
_MASTER_SEED_ENV = "PROJECT_REPORT_MASTER_SEED"

_REPO_ROOT = Path(__file__).resolve().parents[2]
_STYLE_REGISTRY_PATH = _REPO_ROOT / "assets" / "style" / "registry.json"

_ACADEMIC_MARKERS = (
    "academy",
    "college",
    "institute",
    "laboratory",
    "laboratories",
    "lab",
    "labs",
    "research center",
    "research centre",
    "school",
    "university",
)
_DOMAIN_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "applied",
        "by",
        "for",
        "from",
        "in",
        "into",
        "of",
        "on",
        "or",
        "project",
        "role",
        "supports",
        "system",
        "technical",
        "the",
        "to",
        "with",
        "work",
    }
)
_FIRST_NAME_POOL = (
    "Adrian",
    "Amara",
    "Beckett",
    "Celeste",
    "Dorian",
    "Elian",
    "Freya",
    "Gideon",
    "Helena",
    "Iris",
    "Julian",
    "Keira",
    "Lucian",
    "Mira",
    "Nolan",
    "Odette",
    "Priya",
    "Quentin",
    "Rhea",
    "Soren",
    "Talia",
    "Vera",
    "Wesley",
    "Yara",
    "Zane",
)
_LAST_NAME_POOL = (
    "Arden",
    "Bennett",
    "Calder",
    "Dawes",
    "Ellis",
    "Farrow",
    "Hart",
    "Vale",
    "Reed",
    "Stone",
    "Voss",
    "Quill",
    "Mercer",
    "Sloane",
    "Kerr",
    "Hale",
    "Lennox",
    "Rowe",
    "Pryce",
    "Winslow",
    "Marlowe",
    "Greer",
    "Byron",
    "Hollis",
    "Sinclair",
)


class SectionModelClient(Protocol):
    def generate(self, prompt) -> object: ...


@dataclass(frozen=True, slots=True)
class RuntimeDependencies:
    config: RuntimeConfig
    master_seed: int
    paper_client: PaperDistillationClient
    section_client: SectionModelClient
    humanizer_client: SectionModelClient | None
    entity_recognizer: EntityRecognizer


def create_services() -> WorkflowServiceContainer:
    """Create the built-in workflow service factory used by the CLI default."""

    dependencies = _load_runtime_dependencies()
    name_repository = SqliteNameRepository(dependencies.config.database_path)

    return WorkflowServiceContainer(
        artifact_store_factory=lambda manifest: ArtifactStore.create(
            dependencies.config, manifest
        ),
        name_repository=name_repository,
        validate_input=_validate_runtime_request,
        allocate_word_budget=allocate_word_budget,
        build_paper_facts=lambda request, store: _build_paper_facts(
            request, store, dependencies
        ),
        build_business_context=lambda request, facts: _build_business_context(
            request, facts
        ),
        build_team=lambda request, business, facts, seed: _build_team_stage(
            request, business, seed, name_repository
        ),
        select_writing_strategy=select_writing_strategy,
        generate_report=lambda request, budget, facts, business, team, writing: _generate_report(
            request,
            budget,
            facts,
            business,
            team,
            writing,
            dependencies,
        ),
        select_visual_style=lambda seed: _select_visual_style(seed),
        build_typst=build_typst,
        compile_and_repair=lambda context, mark_repairing: _compile_and_repair(
            context, dependencies, mark_repairing
        ),
        validate_pdf=validate_pdf,
        master_seed=dependencies.master_seed,
        task_id_factory=_task_id_factory,
    )


def _load_runtime_dependencies() -> RuntimeDependencies:
    config = _load_runtime_config()
    master_seed = _load_master_seed()
    section_client = _load_factory_object(
        _SECTION_CLIENT_ENV,
        required=True,
        description="section model client factory",
    )
    paper_client = _load_factory_object(
        _PAPER_CLIENT_ENV,
        required=False,
        description="paper model client factory",
    ) or section_client
    humanizer_client = _load_factory_object(
        _HUMANIZER_CLIENT_ENV,
        required=False,
        description="Humanizer model client factory",
    )
    verify_nlp_runtime()
    entity_recognizer = SpacyEntityRecognizer()
    return RuntimeDependencies(
        config=config,
        master_seed=master_seed,
        paper_client=paper_client,
        section_client=section_client,
        humanizer_client=humanizer_client,
        entity_recognizer=entity_recognizer,
    )


def _load_runtime_config() -> RuntimeConfig:
    skill_root = Path(os.environ.get(_SKILL_ROOT_ENV, str(_REPO_ROOT)))
    source_dify_yaml = Path(
        os.environ.get(
            _SOURCE_DIFY_ENV,
            str(_REPO_ROOT / "references" / "dify-dataflow" / "manifest.json"),
        )
    )
    typst_executable = Path(os.environ.get(_TYPST_ENV, "typst"))
    return RuntimeConfig(
        skill_root=skill_root,
        source_dify_yaml=source_dify_yaml,
        typst_executable=typst_executable,
    )


def _load_master_seed() -> int:
    raw = os.environ.get(_MASTER_SEED_ENV, "20260717")
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{_MASTER_SEED_ENV} must be an integer") from exc
    return value


def _load_factory_object(
    env_name: str,
    *,
    required: bool,
    description: str,
):
    reference = os.environ.get(env_name)
    if not reference:
        if required:
            raise RuntimeError(
                f"{description} is not configured; set {env_name}=module:function"
            )
        return None
    module_name, separator, attribute = reference.partition(":")
    if not separator or not module_name or not attribute:
        raise RuntimeError(f"{env_name} must use module:function syntax")
    module = importlib.import_module(module_name)
    factory = getattr(module, attribute, None)
    if not callable(factory):
        raise RuntimeError(f"{description} is not callable: {reference}")
    return factory()


def _validate_runtime_request(request: ReportRequest) -> None:
    validated = validate_request(
        request.name,
        request.organization,
        request.position,
        request.work_content,
        request.team_position,
        request.total_words,
        [request.pdf_path],
    )
    if validated != request:
        raise ValueError("request JSON changed during runtime validation")


def _build_paper_facts(
    request: ReportRequest,
    store: ArtifactStore,
    dependencies: RuntimeDependencies,
) -> TechnicalFacts:
    extracted = extract_pdf(request.pdf_path)
    cleaned = clean_extracted_paper(extracted)
    return distill_paper(
        cleaned,
        client=dependencies.paper_client,
        artifact_store=store,
    )


def _build_business_context(
    request: ReportRequest,
    facts: TechnicalFacts,
) -> BusinessContext:
    organization_kind = _organization_kind(request.organization)
    return BusinessContext(
        organization=request.organization,
        organization_kind=organization_kind,
        domain=_derive_domain(request, facts, organization_kind=organization_kind),
        role_required=(organization_kind == "corporate"),
    )


def _organization_kind(organization: str) -> str:
    lowered = " ".join(organization.casefold().split())
    return (
        "academic"
        if any(marker in lowered for marker in _ACADEMIC_MARKERS)
        else "corporate"
    )


def _derive_domain(
    request: ReportRequest,
    facts: TechnicalFacts,
    *,
    organization_kind: str,
) -> str:
    sources = " ".join(
        (
            request.position,
            request.work_content,
            " ".join(facts.technical_terms[:4]),
            " ".join(fact.statement for fact in facts.facts[:2]),
        )
    )
    tokens = [
        token.casefold()
        for token in re.findall(r"[A-Za-z][A-Za-z-]{2,}", sources)
        if token.casefold() not in _DOMAIN_STOPWORDS
    ]
    ordered: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        if token in seen:
            continue
        seen.add(token)
        ordered.append(token)
    if ordered:
        return " ".join(ordered[:6])
    if organization_kind == "academic":
        return "research and technical analysis"
    return "technical development and operational validation"


def _build_team_stage(
    request: ReportRequest,
    business: BusinessContext,
    seed: int,
    repository: SqliteNameRepository,
) -> TeamStageResult:
    team_size = random.Random(seed).randint(5, 9)
    candidates = _select_name_candidates(
        count=team_size - 1,
        seed=seed,
        repository=repository,
        user_name=request.name,
    )
    composition = build_team(
        TeamBuildInput(
            request=request,
            business_context=business,
            team_size=team_size,
            candidates=candidates,
        )
    )
    return TeamStageResult(artifact=composition, reserved_names=candidates)


def _select_name_candidates(
    *,
    count: int,
    seed: int,
    repository: SqliteNameRepository,
    user_name: str,
) -> tuple[NameCandidate, ...]:
    if count <= 0:
        return ()
    rng = random.Random(seed ^ 0x5A17)
    pairs = [
        NameCandidate(first_name=first_name, last_name=last_name)
        for first_name in _FIRST_NAME_POOL
        for last_name in _LAST_NAME_POOL
    ]
    rng.shuffle(pairs)
    selected: list[NameCandidate] = []
    for candidate in pairs:
        if repository.is_unavailable(candidate.full_name):
            continue
        if _conflicts_with_user_name(candidate, user_name):
            continue
        probe = tuple([*selected, candidate])
        try:
            from project_report.names.similarity import assert_name_candidates_allowed

            assert_name_candidates_allowed(probe)
        except ValueError:
            continue
        selected.append(candidate)
        if len(selected) == count:
            return tuple(selected)
    raise RuntimeError("not enough deterministic fictional names for the frozen team size")


def _conflicts_with_user_name(candidate: NameCandidate, user_name: str) -> bool:
    parts = user_name.strip().split()
    if not parts:
        return True
    user_first = normalize_name_part(parts[0])
    user_last = normalize_name_part(parts[-1])
    user_full = normalize_full_name(user_name)
    candidate_first = normalize_name_part(candidate.first_name)
    candidate_last = normalize_name_part(candidate.last_name)
    candidate_full = normalize_full_name(candidate.full_name)
    if (
        candidate_first == user_first
        or candidate_last == user_last
        or candidate_full == user_full
    ):
        return True
    return (
        max(
            similarity_ratio(candidate_first, user_first),
            similarity_ratio(candidate_last, user_last),
            similarity_ratio(candidate_full, user_full),
        )
        >= DEFAULT_SIMILARITY_THRESHOLD
    )


def _generate_report(
    request: ReportRequest,
    budget: WordBudget,
    facts: TechnicalFacts,
    business: BusinessContext,
    team,
    writing: WritingStrategySelection,
    dependencies: RuntimeDependencies,
) -> ReportIR:
    base_context = {
        "primary_organization": request.organization,
        "business_context": business,
        "technical_facts": facts,
        "team": team,
    }
    executive_summary = _generate_section_with_optional_humanizer(
        "executive_summary",
        {
            **base_context,
            "word_budget": budget.executive_summary,
            "writing_strategy": (
                "Use a concise, report-grade opening with a detailed executive summary."
            ),
        },
        budget.executive_summary,
        facts,
        request,
        writing,
        dependencies,
    )
    background_goals = _generate_section_with_optional_humanizer(
        "background_goals",
        {
            **base_context,
            "word_budget": budget.background_goals,
            "strategies": writing,
        },
        budget.background_goals,
        facts,
        request,
        writing,
        dependencies,
    )
    technical_solution = _generate_section_with_optional_humanizer(
        "technical_solution",
        {
            **base_context,
            "word_budget": budget.technical_solution,
            "writing_strategy": writing.technical_solution,
        },
        budget.technical_solution,
        facts,
        request,
        writing,
        dependencies,
    )
    outcomes = _generate_section_with_optional_humanizer(
        "outcomes",
        {
            **base_context,
            "word_budget": budget.outcomes,
            "writing_strategy": writing.outcomes,
        },
        budget.outcomes,
        facts,
        request,
        writing,
        dependencies,
    )
    report = assemble_report_ir(
        subtitle=None,
        executive_summary=executive_summary,
        background_goals=background_goals,
        team=team,
        technical_solution=technical_solution,
        outcomes=outcomes,
        conclusion=None,
        conclusion_word_target=budget.conclusion,
    )
    _validate_generated_report(report, request, budget, writing, facts, dependencies)
    return report


def _generate_section_with_optional_humanizer(
    section_id: str,
    prompt_context: Mapping[str, object],
    word_target: int,
    facts: TechnicalFacts,
    request: ReportRequest,
    writing: WritingStrategySelection,
    dependencies: RuntimeDependencies,
):
    section = generate_section(
        section_id,
        prompt_context,
        _prompt_registry(),
        dependencies.section_client,
    )
    if dependencies.humanizer_client is None:
        return section
    validation_context = validation_context_from_frozen_inputs(
        request=request,
        budget=WordBudget(
            total=word_target,
            executive_summary=word_target if section_id == "executive_summary" else 0,
            background_goals=word_target if section_id == "background_goals" else 0,
            team=0,
            technical_solution=word_target if section_id == "technical_solution" else 0,
            outcomes=word_target if section_id == "outcomes" else 0,
            conclusion=0,
        ),
        strategies=writing,
        technical_facts=facts,
    )
    spec = get_prompt_spec(
        {
            "executive_summary": "report.title_summary.v1",
            "background_goals": "report.background_goals.v1",
            "technical_solution": "report.technical_solution.v1",
            "outcomes": "report.outcomes_impact.v1",
        }[section_id]
    )
    schema = _load_json(_REPO_ROOT / "assets" / "prompts" / spec.output_schema_file)
    return humanize_section(
        section_id,
        section,
        schema=schema,
        selected_language="English",
        primary_organization=request.organization,
        allowed_fact_ids=validation_context.allowed_fact_ids,
        allowed_quantitative_claims=validation_context.allowed_quantitative_claims,
        word_target=word_target,
        model_client=dependencies.humanizer_client,
        validation_context=validation_context,
        entity_recognizer=dependencies.entity_recognizer,
    )


def _validate_generated_report(
    report: ReportIR,
    request: ReportRequest,
    budget: WordBudget,
    writing: WritingStrategySelection,
    facts: TechnicalFacts,
    dependencies: RuntimeDependencies,
) -> None:
    context = validation_context_from_frozen_inputs(
        request=request,
        budget=budget,
        strategies=writing,
        technical_facts=facts,
    ).model_copy(
        update={
            "allowed_person_names": tuple(member.full_name for member in report.team.members),
            "allowed_language_exemptions": (
                report.document_title,
                report.executive_summary.section_title,
                report.background_goals.section_title,
                "Team Composition",
                report.technical_solution.section_title,
                report.outcomes.section_title,
                report.conclusion.section_title,
                *(member.role for member in report.team.members if member.role is not None),
            ),
        }
    )
    validation = validate_report_ir(
        report,
        context=context,
        entity_recognizer=dependencies.entity_recognizer,
    )
    if not validation.is_valid:
        raise ValueError(
            "generated report failed validation: " + ", ".join(validation.error_codes)
        )


@lru_cache(maxsize=1)
def _prompt_registry():
    from project_report.prompts.registry import PROMPT_REGISTRY

    return PROMPT_REGISTRY


@lru_cache(maxsize=1)
def _style_registry():
    return load_style_registry(_STYLE_REGISTRY_PATH)


def _select_visual_style(seed: int) -> StyleSpec:
    registry = _style_registry()
    return assemble_style(registry, select_style(registry, seed))


def _compile_and_repair(
    context: CompileWorkflowContext,
    dependencies: RuntimeDependencies,
    mark_repairing: Callable[[], None],
) -> Path:
    attempt = compile_typst(
        dependencies.config.typst_executable,
        context.source_path,
        context.run_root / "report.pdf",
        context.run_root,
    )
    if attempt.succeeded:
        return context.run_root / "report.pdf"
    mark_repairing()
    repair_context = CompileRepairContext(
        executable=dependencies.config.typst_executable,
        source=context.source_path,
        output=context.run_root / "report.pdf",
        root=context.run_root,
        audit_dir=context.run_root / "compile-audit",
        style_id=_read_json_value(
            context.artifact_store.artifact_path("style/visual-style.json"), "style_id"
        ),
        skeleton=_read_json_value(
            context.artifact_store.artifact_path("style/visual-style.json"), "skeleton"
        ),
        manifest_hash=context.frozen_hashes["manifest"],
        input_hash=context.frozen_hashes["input"],
        report_hash=context.frozen_hashes["report_content"],
        style_hash=context.frozen_hashes["visual_style"],
        artifact_hashes=_repair_artifact_hashes(context),
    )
    manifest = RunManifest.model_validate(
        json.loads(context.artifact_store.manifest_path.read_text(encoding="utf-8"))
    )
    repaired = repair_compile_failure(manifest, repair_context)
    if repaired.succeeded:
        return context.run_root / "report.pdf"
    details = repaired.stderr.strip() or repaired.launch_error or "Typst compile failed"
    raise RecoverableWorkflowError(details)


def _repair_artifact_hashes(
    context: CompileWorkflowContext,
) -> dict[str, str]:
    tracked = {
        "paper_facts": "paper/technical-facts.json",
        "business_context": "business/context.json",
        "team": "team/composition.json",
        "writing_strategy": "writing_strategy/selection.json",
    }
    return {
        str(context.artifact_store.artifact_path(relative)): context.frozen_hashes[name]
        for name, relative in tracked.items()
        if name in context.frozen_hashes
    }


def _read_json_value(path: Path, field: str) -> str:
    payload = _load_json(path)
    value = payload.get(field)
    if not isinstance(value, str) or not value:
        raise PermanentWorkflowError(f"missing {field} in frozen style artifact")
    return value


def _load_json(path: Path) -> dict[str, object]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise TypeError(f"expected one JSON object in {path}")
    return payload


def _task_id_factory() -> str:
    import uuid

    return uuid.uuid4().hex


__all__ = [
    "create_services",
    "RuntimeDependencies",
]
