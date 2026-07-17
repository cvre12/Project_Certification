from __future__ import annotations

import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

from project_report.models.input import ReportRequest
from project_report.paper.models import ProhibitedPaperMetadata, TechnicalFact, TechnicalFacts
from project_report.workflow.runner import run_workflow


def _request(tmp_path: Path) -> ReportRequest:
    paper = tmp_path / "paper.pdf"
    paper.write_bytes(b"%PDF-test")
    return ReportRequest(
        name="Morgan Reed",
        organization="Northbridge Systems",
        position="Project Lead",
        work_content="Coordinates validation activities for operational review.",
        team_position=1,
        total_words=1000,
        pdf_path=paper,
    )


class _FakeSectionClient:
    def __init__(self) -> None:
        self.schema_titles: list[str] = []

    def generate(self, prompt) -> object:
        title = prompt.response_schema["title"]
        self.schema_titles.append(title)
        if title == "ReportTitleSummary":
            return {
                "document_title": "Reliable Validation Architecture",
                "section_title": "Executive Summary",
                "paragraphs": [
                    "Northbridge Systems applies a reliable validation architecture for controlled operational review."
                ],
                "numbered_items": [],
                "used_fact_ids": ["fact-001"],
            }
        if title == "ReportBackgroundGoals":
            return {
                "section_title": "Background and Goals",
                "paragraphs": [
                    "Operational complexity requires a controlled validation boundary for delivery review."
                ],
                "numbered_items": [],
                "goals": [
                    "Separate validation concerns from deployment concerns."
                ],
                "table": None,
                "used_fact_ids": ["fact-001"],
            }
        if title == "ReportTechnicalSolution":
            return {
                "section_title": "Technical Solution",
                "paragraphs": [
                    "The system isolates validation from deployment through a stable review layer."
                ],
                "numbered_items": [],
                "modules": ["Validation Layer"],
                "table": None,
                "used_fact_ids": ["fact-001"],
            }
        if title == "ReportOutcomesImpact":
            return {
                "section_title": "Outcomes",
                "paragraphs": [
                    "The architecture supports repeatable operational review and reusable validation practice."
                ],
                "numbered_items": [],
                "outcomes": ["Clearer validation boundaries"],
                "table": None,
                "used_fact_ids": ["fact-001"],
            }
        raise AssertionError(f"unexpected schema title: {title}")


def _fake_facts() -> TechnicalFacts:
    return TechnicalFacts(
        facts=(
            TechnicalFact(
                fact_id="fact-001",
                category="methods",
                statement="The system isolates validation from deployment.",
                source_pages=(1,),
                confidence=1.0,
                allowed_for_report=True,
            ),
        ),
        technical_terms=("Validation Layer",),
        prohibited=ProhibitedPaperMetadata(
            paper_title=None,
            authors=(),
            affiliations=(),
            organizations=(),
            doi=None,
            publication_details=(),
            dates=(),
            references_citations=(),
            patents_ip_identifiers=(),
            formulas_equations=(),
            figure_table_content_captions=(),
        ),
    )


def test_default_runtime_factory_requires_section_model_client_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from project_report.workflow import runtime

    monkeypatch.delenv("PROJECT_REPORT_SECTION_MODEL_FACTORY", raising=False)

    with pytest.raises(RuntimeError, match="section model client factory"):
        runtime.create_services()


def test_default_runtime_runs_with_builtin_factory_and_derived_conclusion(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from project_report.workflow import runtime

    fake_module = ModuleType("fake_runtime_clients")
    section_client = _FakeSectionClient()
    fake_module.create_section_client = lambda: section_client
    sys.modules[fake_module.__name__] = fake_module
    monkeypatch.setenv(
        "PROJECT_REPORT_SECTION_MODEL_FACTORY",
        f"{fake_module.__name__}:create_section_client",
    )
    monkeypatch.setenv("PROJECT_REPORT_SKILL_ROOT", str(tmp_path / "skill"))
    monkeypatch.setenv("PROJECT_REPORT_TYPST_EXECUTABLE", str(tmp_path / "typst.exe"))
    monkeypatch.setattr(runtime, "verify_nlp_runtime", lambda: None)
    monkeypatch.setattr(runtime, "SpacyEntityRecognizer", lambda: _NoEntities())
    monkeypatch.setattr(runtime, "_build_paper_facts", lambda request, store, deps: _fake_facts())
    monkeypatch.setattr(runtime, "_validate_generated_report", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        runtime,
        "build_typst",
        lambda report, style, run_root: _write_typst_stub(run_root),
    )
    monkeypatch.setattr(
        runtime,
        "_compile_and_repair",
        lambda context, dependencies, mark_repairing: _write_pdf_stub(context.run_root),
    )
    monkeypatch.setattr(runtime, "validate_pdf", lambda *args, **kwargs: True)

    services = runtime.create_services()
    result = run_workflow(_request(tmp_path), services)

    assert result.state_history[-1] == "completed"
    report_payload = json.loads(
        (tmp_path / "skill" / ".runs" / result.task_id / "report" / "report.json").read_text(
            encoding="utf-8"
        )
    )
    assert report_payload["document_title"] == "Reliable Validation Architecture"
    assert report_payload["conclusion"]["section_title"] == "Conclusion and Outlook"
    assert section_client.schema_titles == [
        "ReportTitleSummary",
        "ReportBackgroundGoals",
        "ReportTechnicalSolution",
        "ReportOutcomesImpact",
    ]


class _NoEntities:
    def recognize(self, text: str):
        return ()


def _write_typst_stub(run_root: Path) -> Path:
    source = run_root / "typst" / "report.typ"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text("= Frozen report", encoding="utf-8")
    return source


def _write_pdf_stub(run_root: Path) -> Path:
    output = run_root / "report.pdf"
    output.write_bytes(b"%PDF-test")
    return output
