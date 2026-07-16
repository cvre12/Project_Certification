from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any

import yaml
from pydantic import BaseModel


class PromptRecord(BaseModel):
    node_id: str
    title: str
    roles: tuple[str, ...]
    system_chars: int
    character_counts: dict[str, int]
    hashes: dict[str, str]
    references: tuple[str, ...]


class CodeRecord(BaseModel):
    node_id: str
    title: str
    chars: int
    sha256: str


class InputReference(BaseModel):
    producer_node: str
    output_variable: str
    location: str


class DeclaredOutput(BaseModel):
    name: str
    definition: dict[str, Any]


class BranchRecord(BaseModel):
    case_id: str
    source_handle: str
    logical_operator: str
    conditions: tuple[dict[str, Any], ...]
    target_node_ids: tuple[str, ...]


class DataFlowNode(BaseModel):
    node_id: str
    title: str
    node_type: str
    upstream_node_ids: tuple[str, ...]
    downstream_node_ids: tuple[str, ...]
    variable_selector_inputs: tuple[InputReference, ...]
    prompt_references: tuple[InputReference, ...]
    code_inputs: tuple[InputReference, ...]
    additional_inputs: tuple[InputReference, ...]
    declared_outputs: tuple[DeclaredOutput, ...]
    branches: tuple[BranchRecord, ...]


class EdgeRecord(BaseModel):
    edge_id: str
    source_node: str
    source_handle: str | None
    target_node: str
    target_handle: str | None
    source_type: str | None
    target_type: str | None
    is_in_loop: bool | None
    is_in_iteration: bool | None


class ConsumerRecord(BaseModel):
    consumer_node: str
    location: str


class ConsumerMapEntry(BaseModel):
    producer_node: str
    output_variable: str
    consumers: tuple[ConsumerRecord, ...]


class StartInput(BaseModel):
    start_node: str
    variable: str
    definition: dict[str, Any]


class EndOutput(BaseModel):
    end_node: str
    variable: str
    value_type: str
    producer_node: str
    output_variable: str


class UnconsumedOutput(BaseModel):
    producer_node: str
    output_variable: str
    node_type: str


class DataFlowManifest(BaseModel):
    node_count: int
    edge_count: int
    nodes: dict[str, DataFlowNode]
    edges: tuple[EdgeRecord, ...]
    consumer_map: tuple[ConsumerMapEntry, ...]
    start_inputs: tuple[StartInput, ...]
    end_outputs: tuple[EndOutput, ...]
    unreachable_node_ids: tuple[str, ...]
    unconsumed_outputs: tuple[UnconsumedOutput, ...]


class ExtractionManifest(BaseModel):
    source_sha256: str
    llm_node_count: int
    code_node_count: int
    prompt_nodes: dict[str, PromptRecord]
    code_nodes: dict[str, CodeRecord]
    dataflow_node_count: int
    dataflow_edge_count: int
    dataflow_artifact: str
    dataflow_workflow: str
    dataflow_sha256: str
    dataflow_workflow_sha256: str


_DIFY_REFERENCE_PATTERN = re.compile(r"\{\{#([^#]+)#\}\}")


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write_exact(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")


def _json_text(value: Any) -> str:
    return (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )


def _split_reference(reference: str) -> tuple[str, str]:
    producer_node, separator, output_variable = reference.partition(".")
    if not separator:
        output_variable = ""
    return producer_node, output_variable


def _referenced_variables(texts: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(
        sorted(
            {
                match.group(1)
                for text in texts
                for match in _DIFY_REFERENCE_PATTERN.finditer(text)
            }
        )
    )


def _prompt_references(prompts: list[dict[str, Any]]) -> tuple[InputReference, ...]:
    references: list[InputReference] = []
    for prompt in prompts:
        role = prompt["role"]
        for index, match in enumerate(
            _DIFY_REFERENCE_PATTERN.finditer(prompt.get("text", ""))
        ):
            producer_node, output_variable = _split_reference(match.group(1))
            references.append(
                InputReference(
                    producer_node=producer_node,
                    output_variable=output_variable,
                    location=f"prompt.{role}[{index}]",
                )
            )
    return tuple(references)


def _variable_selector_inputs(payload: dict[str, Any]) -> tuple[InputReference, ...]:
    references: list[InputReference] = []

    def visit(value: Any, path: str) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                child_path = f"{path}.{key}" if path else key
                if key == "variable_selector" and isinstance(child, list) and child:
                    references.append(
                        InputReference(
                            producer_node=str(child[0]),
                            output_variable=str(child[1]) if len(child) > 1 else "",
                            location=child_path,
                        )
                    )
                else:
                    visit(child, child_path)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                visit(child, f"{path}[{index}]")

    visit(payload, "")
    return tuple(references)


def _code_inputs(payload: dict[str, Any]) -> tuple[InputReference, ...]:
    references: list[InputReference] = []
    for variable in payload.get("variables") or []:
        selector = variable.get("value_selector") or []
        if not selector:
            continue
        references.append(
            InputReference(
                producer_node=str(selector[0]),
                output_variable=str(selector[1]) if len(selector) > 1 else "",
                location=f"code.variables.{variable.get('variable', '')}",
            )
        )
    return tuple(references)


def _declared_outputs(payload: dict[str, Any]) -> tuple[DeclaredOutput, ...]:
    node_type = payload.get("type")
    if node_type == "start":
        return tuple(
            DeclaredOutput(name=item["variable"], definition=dict(item))
            for item in payload.get("variables") or []
        )
    if node_type == "code":
        return tuple(
            DeclaredOutput(name=name, definition=dict(definition))
            for name, definition in (payload.get("outputs") or {}).items()
        )
    if node_type == "parameter-extractor":
        return tuple(
            DeclaredOutput(name=item["name"], definition=dict(item))
            for item in payload.get("parameters") or []
        )
    return ()


def _additional_inputs(payload: dict[str, Any]) -> tuple[InputReference, ...]:
    node_type = payload.get("type")
    if node_type == "parameter-extractor":
        selector = payload.get("query") or []
        if selector:
            return (
                InputReference(
                    producer_node=str(selector[0]),
                    output_variable=str(selector[1]) if len(selector) > 1 else "",
                    location="query",
                ),
            )
    if node_type == "end":
        return tuple(
            InputReference(
                producer_node=str(item["value_selector"][0]),
                output_variable=str(item["value_selector"][1]),
                location=f"end.outputs.{item['variable']}",
            )
            for item in payload.get("outputs") or []
        )
    return ()


def _build_dataflow(
    nodes: list[dict[str, Any]], edges: list[dict[str, Any]]
) -> DataFlowManifest:
    node_by_id = {str(node["id"]): node for node in nodes}
    if len(node_by_id) != len(nodes):
        raise ValueError("Dify graph contains duplicate node IDs")

    edge_records: list[EdgeRecord] = []
    for edge in edges:
        source = str(edge["source"])
        target = str(edge["target"])
        if source not in node_by_id:
            raise ValueError(f"Dangling edge source node: {source}")
        if target not in node_by_id:
            raise ValueError(f"Dangling edge target node: {target}")
        edge_data = edge.get("data") or {}
        edge_records.append(
            EdgeRecord(
                edge_id=str(edge["id"]),
                source_node=source,
                source_handle=edge.get("sourceHandle"),
                target_node=target,
                target_handle=edge.get("targetHandle"),
                source_type=edge_data.get("sourceType"),
                target_type=edge_data.get("targetType"),
                is_in_loop=edge_data.get("isInLoop"),
                is_in_iteration=edge_data.get("isInIteration"),
            )
        )

    upstream: dict[str, set[str]] = {node_id: set() for node_id in node_by_id}
    downstream: dict[str, set[str]] = {node_id: set() for node_id in node_by_id}
    for edge in edge_records:
        downstream[edge.source_node].add(edge.target_node)
        upstream[edge.target_node].add(edge.source_node)

    consumer_map: dict[tuple[str, str], list[ConsumerRecord]] = {}
    dataflow_nodes: dict[str, DataFlowNode] = {}
    start_inputs: list[StartInput] = []
    end_outputs: list[EndOutput] = []

    for node_id, node in node_by_id.items():
        payload = node["data"]
        prompts = payload.get("prompt_template") or []
        prompt_references = _prompt_references(prompts)
        variable_inputs = _variable_selector_inputs(payload)
        code_inputs = _code_inputs(payload)
        additional_inputs = _additional_inputs(payload)

        all_inputs = (
            prompt_references + variable_inputs + code_inputs + additional_inputs
        )
        for reference in all_inputs:
            if reference.producer_node not in node_by_id:
                raise ValueError(
                    "Dangling node reference "
                    f"{reference.producer_node} at {node_id}:{reference.location}"
                )
            key = (reference.producer_node, reference.output_variable)
            consumer_map.setdefault(key, []).append(
                ConsumerRecord(
                    consumer_node=node_id,
                    location=reference.location,
                )
            )

        branches: list[BranchRecord] = []
        for case in payload.get("cases") or []:
            case_id = str(case.get("case_id", case["id"]))
            targets = sorted(
                {
                    edge.target_node
                    for edge in edge_records
                    if edge.source_node == node_id
                    and edge.source_handle == case_id
                }
            )
            branches.append(
                BranchRecord(
                    case_id=case_id,
                    source_handle=case_id,
                    logical_operator=case.get("logical_operator", ""),
                    conditions=tuple(case.get("conditions") or []),
                    target_node_ids=tuple(targets),
                )
            )

        declared_outputs = _declared_outputs(payload)
        dataflow_nodes[node_id] = DataFlowNode(
            node_id=node_id,
            title=payload.get("title", ""),
            node_type=payload.get("type", ""),
            upstream_node_ids=tuple(sorted(upstream[node_id])),
            downstream_node_ids=tuple(sorted(downstream[node_id])),
            variable_selector_inputs=variable_inputs,
            prompt_references=prompt_references,
            code_inputs=code_inputs,
            additional_inputs=additional_inputs,
            declared_outputs=declared_outputs,
            branches=tuple(branches),
        )

        if payload.get("type") == "start":
            start_inputs.extend(
                StartInput(
                    start_node=node_id,
                    variable=item["variable"],
                    definition=dict(item),
                )
                for item in payload.get("variables") or []
            )
        if payload.get("type") == "end":
            end_outputs.extend(
                EndOutput(
                    end_node=node_id,
                    variable=item["variable"],
                    value_type=item.get("value_type", ""),
                    producer_node=str(item["value_selector"][0]),
                    output_variable=str(item["value_selector"][1]),
                )
                for item in payload.get("outputs") or []
            )

    for node_id, record in dataflow_nodes.items():
        for output in record.declared_outputs:
            consumer_map.setdefault((node_id, output.name), [])

    consumer_entries = tuple(
        ConsumerMapEntry(
            producer_node=producer,
            output_variable=output,
            consumers=tuple(
                sorted(
                    consumers,
                    key=lambda item: (item.consumer_node, item.location),
                )
            ),
        )
        for (producer, output), consumers in sorted(consumer_map.items())
    )

    unconsumed_outputs = tuple(
        UnconsumedOutput(
            producer_node=node_id,
            output_variable=output.name,
            node_type=record.node_type,
        )
        for node_id, record in sorted(dataflow_nodes.items())
        for output in record.declared_outputs
        if not consumer_map[(node_id, output.name)]
    )

    reachable: set[str] = set()
    pending = [
        node_id
        for node_id, record in dataflow_nodes.items()
        if record.node_type == "start"
    ]
    while pending:
        node_id = pending.pop()
        if node_id in reachable:
            continue
        reachable.add(node_id)
        pending.extend(downstream[node_id] - reachable)

    return DataFlowManifest(
        node_count=len(dataflow_nodes),
        edge_count=len(edge_records),
        nodes=dataflow_nodes,
        edges=tuple(edge_records),
        consumer_map=consumer_entries,
        start_inputs=tuple(start_inputs),
        end_outputs=tuple(end_outputs),
        unreachable_node_ids=tuple(sorted(set(node_by_id) - reachable)),
        unconsumed_outputs=unconsumed_outputs,
    )


def _readable_dataflow_workflow(dataflow: DataFlowManifest) -> str:
    lines = [
        "# Dify Data Flow",
        "",
        f"Nodes: {dataflow.node_count}",
        f"Edges: {dataflow.edge_count}",
        "",
        "## Nodes",
        "",
    ]
    for node_id, node in dataflow.nodes.items():
        upstream = ", ".join(node.upstream_node_ids) or "none"
        downstream = ", ".join(node.downstream_node_ids) or "none"
        lines.extend(
            [
                f"- `{node_id}` — {node.title} (`{node.node_type}`)",
                f"  - upstream: {upstream}",
                f"  - downstream: {downstream}",
            ]
        )
        for branch in node.branches:
            targets = ", ".join(branch.target_node_ids) or "none"
            lines.append(f"  - branch `{branch.source_handle}` -> {targets}")
        for input_reference in node.additional_inputs:
            lines.append(
                f"  - additional input `{input_reference.location}`: "
                f"`{input_reference.producer_node}."
                f"{input_reference.output_variable}`"
            )

    lines.extend(["", "## Edges", ""])
    for edge in dataflow.edges:
        lines.append(
            f"- `{edge.edge_id}`: `{edge.source_node}`[{edge.source_handle}] -> "
            f"`{edge.target_node}`[{edge.target_handle}] "
            f"({edge.source_type} -> {edge.target_type})"
        )

    lines.extend(["", "## Unconsumed Outputs", ""])
    for output in dataflow.unconsumed_outputs:
        lines.append(
            f"- `{output.producer_node}.{output.output_variable}` "
            f"(`{output.node_type}`)"
        )
    return "\n".join(lines) + "\n"


def extract_dify_assets(source: Path, destination: Path) -> ExtractionManifest:
    source = Path(source)
    destination = Path(destination)
    source_bytes = source.read_bytes()
    data = yaml.safe_load(source_bytes)
    graph = data["workflow"]["graph"]
    nodes = graph["nodes"]
    dataflow = _build_dataflow(nodes, graph["edges"])

    prompt_records: dict[str, PromptRecord] = {}
    code_records: dict[str, CodeRecord] = {}

    for node in nodes:
        node_id = str(node["id"])
        payload = node["data"]
        node_type = payload.get("type")

        if node_type == "code":
            code = payload["code"]
            code_records[node_id] = CodeRecord(
                node_id=node_id,
                title=payload.get("title", ""),
                chars=len(code),
                sha256=_sha256(code),
            )
            _write_exact(destination / "dify-code" / f"{node_id}.py", code)

        if node_type != "llm":
            continue

        prompts = payload.get("prompt_template") or []
        by_role = {item["role"]: item.get("text", "") for item in prompts}
        prompt_records[node_id] = PromptRecord(
            node_id=node_id,
            title=payload.get("title", ""),
            roles=tuple(by_role),
            system_chars=len(by_role.get("system", "")),
            character_counts={role: len(text) for role, text in by_role.items()},
            hashes={role: _sha256(text) for role, text in by_role.items()},
            references=_referenced_variables(tuple(by_role.values())),
        )
        body = "\n\n".join(
            f"## {role}\n\n{text}" for role, text in by_role.items()
        )
        _write_exact(destination / "dify-prompts" / f"{node_id}.md", body)

    dataflow_text = _json_text(dataflow.model_dump(mode="json"))
    dataflow_workflow = _readable_dataflow_workflow(dataflow)
    _write_exact(destination / "dify-dataflow" / "manifest.json", dataflow_text)
    _write_exact(destination / "dify-dataflow" / "workflow.md", dataflow_workflow)

    manifest = ExtractionManifest(
        source_sha256=hashlib.sha256(source_bytes).hexdigest(),
        llm_node_count=len(prompt_records),
        code_node_count=len(code_records),
        prompt_nodes=prompt_records,
        code_nodes=code_records,
        dataflow_node_count=dataflow.node_count,
        dataflow_edge_count=dataflow.edge_count,
        dataflow_artifact="dify-dataflow/manifest.json",
        dataflow_workflow="dify-dataflow/workflow.md",
        dataflow_sha256=_sha256(dataflow_text),
        dataflow_workflow_sha256=_sha256(dataflow_workflow),
    )
    manifest_text = _json_text(manifest.model_dump(mode="json"))
    _write_exact(destination / "dify-prompts" / "manifest.json", manifest_text)
    return manifest
