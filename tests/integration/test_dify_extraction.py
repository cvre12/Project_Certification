from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

from project_report.config import RuntimeConfig
from project_report.migration.dify_extract import extract_dify_assets


SOURCE_DIFY_YAML = Path(
    r"C:\Users\Administrator\Desktop\dify工作流\项目报告书-前端-标题强化 (22).yml"
)


@pytest.fixture
def dify_yaml(tmp_path: Path) -> Path:
    config = RuntimeConfig(
        skill_root=tmp_path,
        source_dify_yaml=SOURCE_DIFY_YAML,
        typst_executable=Path("typst"),
    )
    return config.source_dify_yaml


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _references(texts: list[str]) -> tuple[str, ...]:
    return tuple(
        sorted(
            {
                part.split("#}}", 1)[0]
                for text in texts
                for part in text.split("{{#")[1:]
            }
        )
    )


def test_extracts_all_prompt_and_code_nodes(dify_yaml: Path, tmp_path: Path) -> None:
    source_before = dify_yaml.read_bytes()
    parsed = yaml.safe_load(source_before)

    manifest = extract_dify_assets(dify_yaml, tmp_path)

    assert manifest.llm_node_count == 19
    assert manifest.code_node_count == 9
    assert manifest.prompt_nodes["1763098408846"].system_chars == 650
    assert manifest.prompt_nodes["1763520306068"].system_chars == 1776
    assert manifest.prompt_nodes["1766111897745"].system_chars == 3250
    assert manifest.prompt_nodes["1766481043855"].system_chars == 969
    assert manifest.prompt_nodes["1766208802413"].system_chars == 3805
    assert manifest.prompt_nodes["1766208886850"].system_chars == 3931
    assert manifest.prompt_nodes["1766209161151"].system_chars == 4139
    assert manifest.prompt_nodes["1770180067687"].system_chars == 3435

    nodes = parsed["workflow"]["graph"]["nodes"]
    llm_nodes = [node for node in nodes if node["data"].get("type") == "llm"]
    code_nodes = [node for node in nodes if node["data"].get("type") == "code"]

    for node in llm_nodes:
        node_id = str(node["id"])
        prompts = node["data"].get("prompt_template") or []
        role_text = {item["role"]: item.get("text", "") for item in prompts}
        record = manifest.prompt_nodes[node_id]
        assert record.node_id == node_id
        assert record.roles == tuple(role_text)
        assert record.character_counts == {
            role: len(text) for role, text in role_text.items()
        }
        assert record.hashes == {role: _sha256(text) for role, text in role_text.items()}
        assert record.references == _references(list(role_text.values()))
        expected_archive = "\n\n".join(
            f"## {role}\n\n{text}" for role, text in role_text.items()
        )
        assert (tmp_path / "dify-prompts" / f"{node_id}.md").read_text(
            encoding="utf-8"
        ) == expected_archive

    for node in code_nodes:
        node_id = str(node["id"])
        code = node["data"]["code"]
        record = manifest.code_nodes[node_id]
        assert record.node_id == node_id
        assert record.chars == len(code)
        assert record.sha256 == _sha256(code)
        assert (tmp_path / "dify-code" / f"{node_id}.py").read_text(
            encoding="utf-8"
        ) == code

    manifest_path = tmp_path / "dify-prompts" / "manifest.json"
    first_manifest_bytes = manifest_path.read_bytes()
    assert json.loads(first_manifest_bytes) == json.loads(
        manifest.model_dump_json(exclude_none=True)
    )

    assert extract_dify_assets(dify_yaml, tmp_path) == manifest
    assert manifest_path.read_bytes() == first_manifest_bytes
    assert dify_yaml.read_bytes() == source_before


def test_archives_complete_data_flow(dify_yaml: Path, tmp_path: Path) -> None:
    manifest = extract_dify_assets(dify_yaml, tmp_path)

    dataflow_path = tmp_path / "dify-dataflow" / "manifest.json"
    dataflow_bytes = dataflow_path.read_bytes()
    dataflow = json.loads(dataflow_bytes)

    assert manifest.dataflow_node_count == 42
    assert manifest.dataflow_edge_count == 46
    assert manifest.dataflow_artifact == "dify-dataflow/manifest.json"
    assert manifest.dataflow_workflow == "dify-dataflow/workflow.md"
    assert manifest.dataflow_sha256 == hashlib.sha256(dataflow_bytes).hexdigest()
    assert dataflow["node_count"] == 42
    assert dataflow["edge_count"] == 46
    assert len(dataflow["nodes"]) == 42
    assert len(dataflow["edges"]) == 46

    first_edge = dataflow["edges"][0]
    assert set(first_edge) == {
        "edge_id",
        "source_node",
        "source_handle",
        "target_node",
        "target_handle",
        "source_type",
        "target_type",
        "is_in_loop",
        "is_in_iteration",
    }

    style_export = dataflow["nodes"]["17736311579330"]
    assert style_export["node_id"] == "17736311579330"
    assert style_export["title"] == "样式兼容导出"
    assert style_export["node_type"] == "code"
    assert style_export["upstream_node_ids"] == ["1773631153001"]
    assert style_export["downstream_node_ids"] == ["1773625898414"]
    assert style_export["code_inputs"] == [
        {
            "producer_node": "1773631153001",
            "output_variable": "style_json",
            "location": "code.variables.style_json",
        }
    ]
    assert any(
        output["name"] == "skeleton" for output in style_export["declared_outputs"]
    )

    branch = dataflow["nodes"]["1773625898414"]
    branch_targets = {
        item["source_handle"]: item["target_node_ids"] for item in branch["branches"]
    }
    assert branch_targets == {
        "true": ["1773625948669"],
        "cd729787-5808-444e-8f6c-58bfb0c57ada": ["17736259642600"],
        "2d346caa-3449-4465-a7ea-bc78dc196737": ["17736259646320"],
        "165a0d92-6ef4-4723-8787-878f65cf3b95": ["17736259649330"],
        "db4107d1-f21c-4c0c-9e63-81f9e866eb71": ["17736259651180"],
        "d7430b3f-f193-42b1-8751-b0ee5e591cf6": ["17736259711820"],
        "d33667f3-a859-4d21-b63d-68b4e212dca8": ["1773631522424"],
        "85d7b64d-d489-4ff7-9f3b-315e0b0a1e76": ["17736315368000"],
        "a5fe2596-445d-4051-8060-49f63495f815": ["17736315304310"],
        "9f2b49b2-692b-4689-b9da-a4aaa60fe539": ["17736315326140"],
    }
    assert all(item["conditions"] for item in branch["branches"])

    unconsumed = {
        (item["producer_node"], item["output_variable"])
        for item in dataflow["unconsumed_outputs"]
    }
    assert ("17683823302440", "document_type") in unconsumed
    assert ("17683823302440", "random_number") in unconsumed
    assert dataflow["start_inputs"]
    assert len(dataflow["end_outputs"]) == 10
    assert dataflow["unreachable_node_ids"] == []

    consumer_entries = {
        (item["producer_node"], item["output_variable"]): item["consumers"]
        for item in dataflow["consumer_map"]
    }
    assert consumer_entries[("17683823302440", "document_type")] == []
    assert consumer_entries[("17683823302440", "random_number")] == []
    assert consumer_entries[("1773631153001", "style_json")] == [
        {
            "consumer_node": "17736311579330",
            "location": "code.variables.style_json",
        }
    ]
    assert (
        "17736311579330",
        "skeleton",
    ) in consumer_entries

    readable_map = (tmp_path / "dify-dataflow" / "workflow.md").read_text(
        encoding="utf-8"
    )
    assert "1773625898414" in readable_map
    assert "1773625948669" in readable_map

    first_dataflow_bytes = dataflow_path.read_bytes()
    first_map_bytes = (tmp_path / "dify-dataflow" / "workflow.md").read_bytes()
    assert manifest.dataflow_workflow_sha256 == hashlib.sha256(
        first_map_bytes
    ).hexdigest()
    assert extract_dify_assets(dify_yaml, tmp_path) == manifest
    assert dataflow_path.read_bytes() == first_dataflow_bytes
    assert (tmp_path / "dify-dataflow" / "workflow.md").read_bytes() == first_map_bytes


def test_archives_parameter_extractor_query_on_node(
    dify_yaml: Path, tmp_path: Path
) -> None:
    extract_dify_assets(dify_yaml, tmp_path)
    dataflow = json.loads(
        (tmp_path / "dify-dataflow" / "manifest.json").read_text(encoding="utf-8")
    )

    parameter_extractor = dataflow["nodes"]["1766373533955"]
    expected_query = {
        "producer_node": "1766373136953",
        "output_variable": "text",
        "location": "query",
    }
    assert parameter_extractor["additional_inputs"] == [expected_query]

    consumer_entry = next(
        entry
        for entry in dataflow["consumer_map"]
        if entry["producer_node"] == "1766373136953"
        and entry["output_variable"] == "text"
    )
    assert consumer_entry["consumers"].count(
        {"consumer_node": "1766373533955", "location": "query"}
    ) == 1

    workflow = (tmp_path / "dify-dataflow" / "workflow.md").read_text(
        encoding="utf-8"
    )
    assert "additional input `query`: `1766373136953.text`" in workflow


def test_rejects_dangling_edge_endpoint(dify_yaml: Path, tmp_path: Path) -> None:
    data = yaml.safe_load(dify_yaml.read_text(encoding="utf-8"))
    data["workflow"]["graph"]["edges"][0]["target"] = "missing-node"
    source = tmp_path / "dangling-edge.yml"
    source.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")

    with pytest.raises(ValueError, match="missing-node"):
        extract_dify_assets(source, tmp_path / "output")


def test_rejects_dangling_prompt_reference(dify_yaml: Path, tmp_path: Path) -> None:
    data = yaml.safe_load(dify_yaml.read_text(encoding="utf-8"))
    llm = next(
        node
        for node in data["workflow"]["graph"]["nodes"]
        if node["data"].get("type") == "llm"
    )
    llm["data"]["prompt_template"][0]["text"] += "{{#missing-node.value#}}"
    source = tmp_path / "dangling-reference.yml"
    source.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")

    with pytest.raises(ValueError, match="missing-node"):
        extract_dify_assets(source, tmp_path / "output")


def test_cli_runs_from_repository_root(dify_yaml: Path, tmp_path: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "scripts/extract_dify_assets.py",
            "--source",
            str(dify_yaml),
            "--destination",
            str(tmp_path / "references"),
        ],
        cwd=Path(__file__).parents[2],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "Extracted 19 LLM nodes and 9 code nodes" in result.stdout
