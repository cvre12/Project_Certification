import json
from pathlib import Path
import re
from threading import Event

import pytest

from project_report.config import RuntimeConfig
from project_report.models.input import ReportRequest, WordBudget
from project_report.models.state import RunManifest
from project_report.paper.models import CleanedPage, CleanedPaper, ComposedPrompt
from project_report.workflow import artifacts as artifact_module
from project_report.workflow.artifacts import ArtifactStore
from project_report.workflow.model_services import distill_paper


def _empty_prohibited() -> dict[str, object]:
    return {
        "paper_title": None,
        "authors": [],
        "affiliations": [],
        "organizations": [],
        "doi": None,
        "publication_details": [],
        "dates": [],
        "references_citations": [],
        "patents_ip_identifiers": [],
        "formulas_equations": [],
        "figure_table_content_captions": [],
    }


def _response_for(prompt: ComposedPrompt) -> str:
    chunk_index = int(re.search(r'chunk_index="(\d+)"', prompt.user).group(1))
    pages = tuple(
        int(value)
        for value in re.search(
            r"<source_pages>([^<]+)</source_pages>", prompt.user
        ).group(1).split(",")
    )
    return json.dumps(
        {
            "facts": [
                {
                    "fact_id": f"fact-{chunk_index}",
                    "category": "methods",
                    "statement": f"Validated method from chunk {chunk_index}.",
                    "source_pages": [pages[0]],
                    "confidence": 0.9,
                    "allowed_for_report": True,
                }
            ],
            "technical_terms": [f"method-{chunk_index}"],
            "prohibited": _empty_prohibited(),
        }
    )


def _paper() -> CleanedPaper:
    words = tuple(f"token-{index}" for index in range(6200))
    return CleanedPaper(
        source_path=Path("paper.pdf"),
        source_sha256="a" * 64,
        pages=(CleanedPage(page_number=1, text=" ".join(words)),),
    )


def _store(tmp_path: Path, task_id: str) -> ArtifactStore:
    request = ReportRequest(
        name="Iris Vale",
        organization="Northbridge Systems",
        position="Research Lead",
        work_content="System validation.",
        team_position=1,
        total_words=6,
        pdf_path=tmp_path / "paper.pdf",
    )
    budget = WordBudget(
        total=6,
        executive_summary=1,
        background_goals=1,
        team=1,
        technical_solution=1,
        outcomes=1,
        conclusion=1,
    )
    manifest = RunManifest.create(
        request,
        budget,
        master_seed=20260717,
        task_id=task_id,
    )
    return ArtifactStore.create(
        RuntimeConfig(
            skill_root=tmp_path / "skill",
            source_dify_yaml=tmp_path / "workflow.yml",
            typst_executable=tmp_path / "typst.exe",
        ),
        manifest,
    )


class SuccessfulClient:
    def generate(self, prompt: ComposedPrompt) -> str:
        return _response_for(prompt)


def _frozen_paths(store: ArtifactStore) -> tuple[Path, ...]:
    return (
        store.run_root / "paper" / "technical-facts.json",
        store.run_root / "paper" / "prohibited-metadata.json",
        store.run_root / "paper" / "extraction-report.json",
    )


def test_candidates_exist_before_merge_and_frozen_outputs_publish_together(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import project_report.workflow.model_services as model_services

    store = _store(tmp_path, "paper-success")
    real_merge = model_services.merge_chunk_facts
    merge_observations: list[tuple[Path, ...]] = []

    def observed_merge(*args: object, **kwargs: object):
        candidates = tuple((store.run_root / "paper" / "chunks").glob("*-candidate.json"))
        merge_observations.append(candidates)
        assert len(candidates) == 2
        assert not any(path.exists() for path in _frozen_paths(store))
        return real_merge(*args, **kwargs)

    monkeypatch.setattr(model_services, "merge_chunk_facts", observed_merge)

    facts = distill_paper(
        _paper(),
        client=SuccessfulClient(),
        artifact_store=store,
        max_workers=2,
    )

    assert len(merge_observations) == 1
    candidate_paths = tuple(
        sorted((store.run_root / "paper" / "chunks").glob("*-candidate.json"))
    )
    assert len(candidate_paths) == 2
    candidate_payloads = tuple(
        json.loads(path.read_text(encoding="utf-8")) for path in candidate_paths
    )
    assert {payload["chunk_index"] for payload in candidate_payloads} == {0, 1}
    assert all(isinstance(payload["response"], str) for payload in candidate_payloads)
    assert all(path.exists() for path in _frozen_paths(store))
    assert json.loads(_frozen_paths(store)[0].read_text(encoding="utf-8")) == (
        facts.model_dump(mode="json")
    )
    assert json.loads(_frozen_paths(store)[1].read_text(encoding="utf-8")) == (
        facts.prohibited.model_dump(mode="json")
    )


def test_invalid_candidate_is_auditable_and_never_publishes_frozen_outputs(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path, "paper-invalid")

    class InvalidSecondClient:
        def generate(self, prompt: ComposedPrompt) -> str:
            if 'chunk_index="1"' in prompt.user:
                return "not-json"
            return _response_for(prompt)

    with pytest.raises(json.JSONDecodeError):
        distill_paper(
            _paper(),
            client=InvalidSecondClient(),
            artifact_store=store,
            max_workers=2,
        )

    candidates = tuple((store.run_root / "paper" / "chunks").glob("*-candidate.json"))
    assert len(candidates) == 2
    payloads = tuple(json.loads(path.read_text(encoding="utf-8")) for path in candidates)
    assert "not-json" in {payload["response"] for payload in payloads}
    assert not any(path.exists() for path in _frozen_paths(store))


def test_model_failure_leaves_attempt_artifacts_and_no_frozen_publication(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path, "paper-model-error")
    first_started = Event()

    class FailingClient:
        def generate(self, prompt: ComposedPrompt) -> str:
            if 'chunk_index="0"' in prompt.user:
                first_started.set()
                return _response_for(prompt)
            assert first_started.wait(timeout=10)
            raise RuntimeError("model unavailable")

    with pytest.raises(RuntimeError, match="model unavailable"):
        distill_paper(
            _paper(),
            client=FailingClient(),
            artifact_store=store,
            max_workers=2,
        )

    candidates = tuple((store.run_root / "paper" / "chunks").glob("*-candidate.json"))
    assert len(candidates) == 2
    payloads = tuple(json.loads(path.read_text(encoding="utf-8")) for path in candidates)
    assert any(payload.get("error", {}).get("type") == "RuntimeError" for payload in payloads)
    assert not any(path.exists() for path in _frozen_paths(store))


def test_frozen_batch_rolls_back_if_any_publication_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _store(tmp_path, "paper-publish-failure")
    real_publish = artifact_module._publish_no_clobber

    def fail_second_frozen_file(source: Path, target: Path) -> None:
        if target.name == "prohibited-metadata.json":
            raise OSError("injected publication failure")
        real_publish(source, target)

    monkeypatch.setattr(
        artifact_module,
        "_publish_no_clobber",
        fail_second_frozen_file,
    )

    with pytest.raises(OSError, match="injected publication failure"):
        distill_paper(
            _paper(),
            client=SuccessfulClient(),
            artifact_store=store,
            max_workers=2,
        )

    assert len(tuple((store.run_root / "paper" / "chunks").glob("*-candidate.json"))) == 2
    assert not any(path.exists() for path in _frozen_paths(store))
