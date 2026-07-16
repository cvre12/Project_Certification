import json
from pathlib import Path
import re
from threading import Barrier, Lock
import time

import pytest
from pydantic import ValidationError

from project_report.config import RuntimeConfig
from project_report.models.input import ReportRequest, WordBudget
from project_report.models.state import RunManifest
from project_report.paper.chunks import chunk_cleaned_paper
from project_report.paper.facts import build_chunk_fact_prompt
from project_report.paper.models import CleanedPage, CleanedPaper, ComposedPrompt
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
    page = int(
        re.search(r"<source_pages>(\d+)", prompt.user).group(1)
    )
    return json.dumps(
        {
            "facts": [
                {
                    "fact_id": f"fact-{chunk_index}",
                    "category": "methods",
                    "statement": f"Bounded fact {chunk_index}.",
                    "source_pages": [page],
                    "confidence": 0.8,
                    "allowed_for_report": True,
                }
            ],
            "technical_terms": [f"bounded-term-{chunk_index}"],
            "prohibited": _empty_prohibited(),
        }
    )


def _store(tmp_path: Path, task_id: str) -> ArtifactStore:
    request = ReportRequest(
        name="Iris Vale",
        organization="TEAM_CONTEXT_SENTINEL",
        position="Research Lead",
        work_content="REPORT_CONTEXT_SENTINEL",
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
    return ArtifactStore.create(
        RuntimeConfig(
            skill_root=tmp_path / "skill",
            source_dify_yaml=tmp_path / "workflow.yml",
            typst_executable=tmp_path / "typst.exe",
        ),
        RunManifest.create(
            request,
            budget,
            master_seed=20260717,
            task_id=task_id,
        ),
    )


def _three_page_paper() -> CleanedPaper:
    pages = tuple(
        CleanedPage(
            page_number=page_number,
            text=" ".join(
                f"PAGE_{page_number}_TOKEN_{index}" for index in range(3000)
            ),
        )
        for page_number in (1, 2, 3)
    )
    return CleanedPaper(
        source_path=Path("FULL_PAPER_PATH_SENTINEL.pdf"),
        source_sha256="b" * 64,
        pages=pages,
    )


def test_each_call_contains_exactly_one_python_owned_chunk_and_no_run_context(
    tmp_path: Path,
) -> None:
    paper = _three_page_paper()
    expected_chunks = chunk_cleaned_paper(paper)

    class RecordingClient:
        def __init__(self) -> None:
            self.prompts: list[ComposedPrompt] = []

        def generate(self, prompt: ComposedPrompt) -> str:
            self.prompts.append(prompt)
            return _response_for(prompt)

    client = RecordingClient()
    distill_paper(
        paper,
        client=client,
        artifact_store=_store(tmp_path, "paper-context"),
        max_workers=2,
    )

    assert len(client.prompts) == len(expected_chunks) == 2
    prompts_by_index = {
        int(re.search(r'chunk_index="(\d+)"', prompt.user).group(1)): prompt
        for prompt in client.prompts
    }
    for chunk in expected_chunks:
        prompt = prompts_by_index[chunk.chunk_index]
        assert prompt == build_chunk_fact_prompt(chunk)
        assert prompt.user.count("<paper_chunk ") == 1
        assert prompt.user.count("</paper_chunk>") == 1
        assert paper.source_path.name not in prompt.system + prompt.user
        for page in paper.pages:
            sentinel = f"PAGE_{page.page_number}_TOKEN_0"
            if page.page_number not in chunk.source_pages:
                assert sentinel not in prompt.user
        for forbidden in (
            "TEAM_CONTEXT_SENTINEL",
            "REPORT_CONTEXT_SENTINEL",
            "STYLE_REGISTRY_SENTINEL",
            "TYPST_SOURCE_SENTINEL",
            "HTML_CONTEXT_SENTINEL",
            "CSS_CONTEXT_SENTINEL",
        ):
            assert forbidden not in prompt.system + prompt.user


def test_parallelism_is_bounded_by_requested_worker_count(tmp_path: Path) -> None:
    words = " ".join(f"token-{index}" for index in range(12500))
    paper = CleanedPaper(
        source_path=Path("paper.pdf"),
        source_sha256="c" * 64,
        pages=(CleanedPage(page_number=1, text=words),),
    )
    expected_chunks = chunk_cleaned_paper(paper)
    first_wave = Barrier(2)
    lock = Lock()
    active = 0
    maximum_active = 0

    class BoundedClient:
        def generate(self, prompt: ComposedPrompt) -> str:
            nonlocal active, maximum_active
            with lock:
                active += 1
                maximum_active = max(maximum_active, active)
            try:
                if int(re.search(r'chunk_index="(\d+)"', prompt.user).group(1)) < 2:
                    first_wave.wait(timeout=10)
                return _response_for(prompt)
            finally:
                with lock:
                    active -= 1

    distill_paper(
        paper,
        client=BoundedClient(),
        artifact_store=_store(tmp_path, "paper-workers"),
        max_workers=2,
    )

    assert len(expected_chunks) == 3
    assert maximum_active == 2


@pytest.mark.parametrize("max_workers", (0, -1, True, 1.5))
def test_invalid_worker_configuration_fails_before_model_calls(
    tmp_path: Path,
    max_workers: object,
) -> None:
    class NeverCalledClient:
        def __init__(self) -> None:
            self.called = False

        def generate(self, prompt: ComposedPrompt) -> str:
            self.called = True
            raise AssertionError("client must not be called")

    client = NeverCalledClient()
    with pytest.raises((TypeError, ValueError), match="max_workers"):
        distill_paper(
            _three_page_paper(),
            client=client,
            artifact_store=_store(
                tmp_path,
                f"invalid-workers-{str(max_workers).replace('.', '_')}",
            ),
            max_workers=max_workers,  # type: ignore[arg-type]
        )
    assert client.called is False


def test_completion_order_does_not_change_canonical_frozen_outputs(
    tmp_path: Path,
) -> None:
    paper = _three_page_paper()

    class OrderedDelayClient:
        def __init__(self, delayed_index: int) -> None:
            self.delayed_index = delayed_index
            self.finish_order: list[int] = []
            self.lock = Lock()

        def generate(self, prompt: ComposedPrompt) -> str:
            index = int(re.search(r'chunk_index="(\d+)"', prompt.user).group(1))
            if index == self.delayed_index:
                time.sleep(0.08)
            with self.lock:
                self.finish_order.append(index)
            return _response_for(prompt)

    first_store = _store(tmp_path, "paper-order-a")
    second_store = _store(tmp_path, "paper-order-b")
    first_client = OrderedDelayClient(delayed_index=0)
    second_client = OrderedDelayClient(delayed_index=1)

    distill_paper(
        paper,
        client=first_client,
        artifact_store=first_store,
        max_workers=2,
    )
    distill_paper(
        paper,
        client=second_client,
        artifact_store=second_store,
        max_workers=2,
    )

    assert first_client.finish_order == [1, 0]
    assert second_client.finish_order == [0, 1]
    for relative_path in (
        "paper/technical-facts.json",
        "paper/prohibited-metadata.json",
        "paper/extraction-report.json",
    ):
        assert first_store.artifact_path(relative_path).read_bytes() == (
            second_store.artifact_path(relative_path).read_bytes()
        )


@pytest.mark.parametrize(
    "invalid_response",
    (
        json.dumps({"facts": [], "technical_terms": []}),
        json.dumps(
            {
                "facts": [],
                "technical_terms": [],
                "prohibited": _empty_prohibited(),
                "chunk_id": "forged",
            }
        ),
    ),
)
def test_missing_or_extra_model_results_fail_closed(
    tmp_path: Path,
    invalid_response: str,
) -> None:
    class InvalidClient:
        def generate(self, prompt: ComposedPrompt) -> str:
            return invalid_response

    store = _store(tmp_path, f"paper-invalid-shape-{len(invalid_response)}")
    with pytest.raises(ValidationError):
        distill_paper(
            _three_page_paper(),
            client=InvalidClient(),
            artifact_store=store,
            max_workers=2,
        )

    assert len(tuple((store.run_root / "paper" / "chunks").glob("*-candidate.json"))) == 2
    assert not (store.run_root / "paper" / "technical-facts.json").exists()
