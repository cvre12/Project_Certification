import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from project_report.config import RuntimeConfig
from project_report.input.validate import validate_request
from project_report.models.state import RunManifest, canonical_hash, derive_seed
from project_report.word_budget.allocate import allocate_word_budget
from project_report.workflow.artifacts import ArtifactStore


def _request(tmp_path: Path):
    pdf_path = tmp_path / "Source Paper.pdf"
    pdf_path.write_bytes(b"%PDF-1.7\n%%EOF\n")
    return validate_request(
        name="Iris Vale",
        organization="Northbridge Systems",
        position="Research Lead",
        work_content="System validation.",
        team_position=3,
        total_words=101,
        pdf_paths=[pdf_path],
    )


def _config(tmp_path: Path) -> RuntimeConfig:
    return RuntimeConfig(
        skill_root=tmp_path / "skill",
        source_dify_yaml=tmp_path / "workflow.yml",
        typst_executable=tmp_path / "typst.exe",
    )


def test_canonical_hash_is_stable_across_mapping_order_and_unicode() -> None:
    left = {"name": "Iris", "work": "系统验证", "nested": {"b": 2, "a": 1}}
    right = {"nested": {"a": 1, "b": 2}, "work": "系统验证", "name": "Iris"}

    assert canonical_hash(left) == canonical_hash(right)
    assert len(canonical_hash(left)) == 64


def test_channel_seeds_are_deterministic_and_independent() -> None:
    seeds_in_one_order = {
        channel: derive_seed(20260716, channel)
        for channel in (
            "team_size",
            "writing_strategy",
            "style_selection",
            "geometry_placement",
        )
    }
    seeds_in_another_order = {
        channel: derive_seed(20260716, channel)
        for channel in (
            "geometry_placement",
            "style_selection",
            "team_size",
            "writing_strategy",
        )
    }

    assert seeds_in_one_order == seeds_in_another_order
    assert len(set(seeds_in_one_order.values())) == 4
    assert derive_seed(20260716, "team_size") == seeds_in_one_order["team_size"]
    assert derive_seed(20260717, "team_size") != seeds_in_one_order["team_size"]


def test_manifest_freezes_inputs_budgets_hashes_and_channel_seeds(
    tmp_path: Path,
) -> None:
    request = _request(tmp_path)
    budget = allocate_word_budget(request.total_words)

    manifest = RunManifest.create(
        request,
        budget,
        master_seed=20260716,
        task_id="task-3-test",
    )

    assert manifest.task_id == "task-3-test"
    assert manifest.state == "word_budget_frozen"
    assert manifest.request == request
    assert manifest.word_budget == budget
    assert manifest.frozen_hashes == {
        "input": canonical_hash(request),
        "word_budget": canonical_hash(budget),
    }
    assert manifest.channel_seeds == {
        "team_size": derive_seed(20260716, "team_size"),
        "writing_strategy": derive_seed(20260716, "writing_strategy"),
        "style_selection": derive_seed(20260716, "style_selection"),
        "geometry_placement": derive_seed(20260716, "geometry_placement"),
    }

    with pytest.raises(ValidationError, match="frozen"):
        manifest.master_seed = 9  # type: ignore[misc]


def test_manifest_rejects_budget_for_a_different_requested_total(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="requested total"):
        RunManifest.create(
            _request(tmp_path),
            allocate_word_budget(100),
            master_seed=20260716,
        )


def test_artifact_store_writes_only_below_runs_root(tmp_path: Path) -> None:
    source_yaml = tmp_path / "workflow.yml"
    source_yaml.write_text("workflow: original\n", encoding="utf-8")
    request = _request(tmp_path)
    source_pdf_bytes = request.pdf_path.read_bytes()
    manifest = RunManifest.create(
        request,
        allocate_word_budget(request.total_words),
        master_seed=20260716,
        task_id="task-3-artifacts",
    )

    store = ArtifactStore.create(_config(tmp_path), manifest)
    artifact_path = store.write_json("derived/outline.json", {"title": "系统报告"})

    assert store.run_root.parent == _config(tmp_path).runs_root
    assert store.run_root.name == manifest.task_id
    assert store.manifest_path == store.run_root / "manifest.json"
    assert json.loads(store.manifest_path.read_text(encoding="utf-8")) == (
        manifest.model_dump(mode="json")
    )
    assert json.loads(artifact_path.read_text(encoding="utf-8")) == {
        "title": "系统报告"
    }
    assert json.loads(
        (store.run_root / "input" / "request.json").read_text(encoding="utf-8")
    ) == request.model_dump(mode="json")
    assert json.loads(
        (store.run_root / "word_budget" / "budget.json").read_text(
            encoding="utf-8"
        )
    ) == manifest.word_budget.model_dump(mode="json")
    assert source_yaml.read_text(encoding="utf-8") == "workflow: original\n"
    assert request.pdf_path.read_bytes() == source_pdf_bytes


@pytest.mark.parametrize("relative_path", ["../escape.json", "/absolute.json"])
def test_artifact_store_rejects_paths_outside_run_root(
    tmp_path: Path,
    relative_path: str,
) -> None:
    request = _request(tmp_path)
    store = ArtifactStore.create(
        _config(tmp_path),
        RunManifest.create(
            request,
            allocate_word_budget(request.total_words),
            master_seed=20260716,
            task_id="task-3-guard",
        ),
    )

    with pytest.raises(ValueError, match="run root"):
        store.write_json(relative_path, {})


def test_artifact_store_rejects_changed_bytes_but_allows_idempotent_write(
    tmp_path: Path,
) -> None:
    request = _request(tmp_path)
    store = ArtifactStore.create(
        _config(tmp_path),
        RunManifest.create(
            request,
            allocate_word_budget(request.total_words),
            master_seed=20260716,
            task_id="task-3-immutable",
        ),
    )

    first_path = store.write_json("business/context.json", {"value": 1})
    assert store.write_json("business/context.json", {"value": 1}) == first_path
    with pytest.raises(FileExistsError, match="frozen artifact"):
        store.write_json("business/context.json", {"value": 2})
