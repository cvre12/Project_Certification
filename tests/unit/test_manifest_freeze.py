import json
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from pydantic import ValidationError

from project_report.config import RuntimeConfig
from project_report.input.validate import validate_request
from project_report.models.state import RunManifest, canonical_hash, derive_seed
from project_report.word_budget.allocate import allocate_word_budget
from project_report.workflow import artifacts as artifact_module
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
    assert manifest.history == (
        "created",
        "input_validated",
        "word_budget_frozen",
    )
    assert manifest.model_dump(mode="json")["history"] == [
        "created",
        "input_validated",
        "word_budget_frozen",
    ]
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
    with pytest.raises(TypeError):
        manifest.history[0] = "changed"  # type: ignore[index,misc]


def test_manifest_rejects_budget_for_a_different_requested_total(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="requested total"):
        RunManifest.create(
            _request(tmp_path),
            allocate_word_budget(100),
            master_seed=20260716,
        )


def _manifest_payload(tmp_path: Path) -> dict:
    request = _request(tmp_path)
    return RunManifest.create(
        request,
        allocate_word_budget(request.total_words),
        master_seed=20260716,
        task_id="task-3-model-validate",
    ).model_dump(mode="json")


def test_direct_manifest_validation_rejects_wrong_seed(tmp_path: Path) -> None:
    payload = _manifest_payload(tmp_path)
    payload["channel_seeds"]["team_size"] += 1

    with pytest.raises(ValidationError, match="channel seeds"):
        RunManifest.model_validate(payload)


def test_direct_manifest_validation_rejects_missing_channel(tmp_path: Path) -> None:
    payload = _manifest_payload(tmp_path)
    del payload["channel_seeds"]["style_selection"]

    with pytest.raises(ValidationError, match="channel seeds"):
        RunManifest.model_validate(payload)


@pytest.mark.parametrize("change", ["changed", "extra"])
def test_direct_manifest_validation_rejects_tampered_hash_mapping(
    tmp_path: Path,
    change: str,
) -> None:
    payload = _manifest_payload(tmp_path)
    if change == "changed":
        payload["frozen_hashes"]["input"] = "0" * 64
    else:
        payload["frozen_hashes"]["unexpected"] = "0" * 64

    with pytest.raises(ValidationError, match="frozen hashes"):
        RunManifest.model_validate(payload)


def test_direct_manifest_validation_rejects_mismatched_budget(
    tmp_path: Path,
) -> None:
    payload = _manifest_payload(tmp_path)
    payload["request"]["total_words"] += 1

    with pytest.raises(ValidationError, match="requested total"):
        RunManifest.model_validate(payload)


def test_direct_manifest_validation_rejects_inconsistent_history(
    tmp_path: Path,
) -> None:
    payload = _manifest_payload(tmp_path)
    payload["history"] = ["created", "word_budget_frozen"]

    with pytest.raises(ValidationError, match="history"):
        RunManifest.model_validate(payload)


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


def test_concurrent_differing_writes_cannot_replace_the_winner(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request = _request(tmp_path)
    store = ArtifactStore.create(
        _config(tmp_path),
        RunManifest.create(
            request,
            allocate_word_budget(request.total_words),
            master_seed=20260716,
            task_id="task-3-concurrent",
        ),
    )
    barrier = Barrier(2)
    real_link = os.link
    real_replace = os.replace

    def synchronized_link(source: Path, target: Path) -> None:
        barrier.wait(timeout=5)
        real_link(source, target)

    def synchronized_replace(source: Path, target: Path) -> None:
        barrier.wait(timeout=5)
        real_replace(source, target)

    monkeypatch.setattr(artifact_module.os, "link", synchronized_link)
    monkeypatch.setattr(artifact_module.os, "replace", synchronized_replace)

    def write(value: int) -> tuple[str, int]:
        try:
            store.write_json("business/race.json", {"value": value})
        except FileExistsError:
            return ("rejected", value)
        except OSError:
            return ("os_error", value)
        return ("published", value)

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(write, [1, 2]))

    assert sorted(status for status, _ in results) == ["published", "rejected"]
    published_value = next(value for status, value in results if status == "published")
    target = store.run_root / "business" / "race.json"
    assert json.loads(target.read_text(encoding="utf-8")) == {
        "value": published_value
    }


def test_artifact_store_rejects_run_root_symlink_escape(tmp_path: Path) -> None:
    config = _config(tmp_path)
    config.runs_root.mkdir(parents=True)
    outside = tmp_path / "outside-runs-root"
    outside.mkdir()
    escaped_run = config.runs_root / "task-3-escaped"
    try:
        escaped_run.symlink_to(outside, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"OS denied directory symlink creation: {error}")

    request = _request(tmp_path)
    manifest = RunManifest.create(
        request,
        allocate_word_budget(request.total_words),
        master_seed=20260716,
        task_id="task-3-escaped",
    )

    with pytest.raises(ValueError, match="runs root"):
        ArtifactStore.create(config, manifest)
    assert list(outside.iterdir()) == []
