from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from project_report.style.assembler import assemble_style
from project_report.style.exporter import export_compatibility
from project_report.style.models import StyleRegistry
from project_report.style.registry import load_style_registry
from project_report.style.selector import select_style


REGISTRY_PATH = Path("assets/style/registry.json")
ORACLE_PATHS = (
    Path("references/dify-code/1773631151001.py"),
    Path("references/dify-code/1773631152001.py"),
    Path("references/dify-code/1773631153001.py"),
    Path("references/dify-code/17736311579330.py"),
)
SEED_CORPUS = (
    0, 1, 2, 3, 5, 7, 8, 10, 11, 12, 17, 19, 20, 24, 32, 36, 40, 41,
    42, 44, 46, 49, 59, 60, 61, 65, 71, 73, 78, 84, 99, 101, 116, 125,
    127, 130, 146, 147, 159, 169, 208, 212, 213, 217, 237, 250, 256, 257,
    273, 297, 781, 1024, 2026, 9173,
)

_ORACLE_RUNNER = r"""
import contextlib
import io
import json
import random
import runpy
import sys

with contextlib.redirect_stdout(io.StringIO()):
    registry_node = runpy.run_path(sys.argv[1], run_name="_style_registry_node")
    selector_node = runpy.run_path(sys.argv[2], run_name="_style_selector_node")
    assembler_node = runpy.run_path(sys.argv[3], run_name="_style_assembler_node")
    exporter_node = runpy.run_path(sys.argv[4], run_name="_style_exporter_node")

results = []
for seed in json.loads(sys.argv[5]):
    random.seed(seed)
    request_result = registry_node["main"]()
    selection_result = selector_node["main"](request_result["style_request_json"])
    style_result = assembler_node["main"](
        selection_result["style_request_json"],
        selection_result["selection_json"],
    )
    export_result = exporter_node["main"](style_result["style_json"])
    results.append({
        "seed": seed,
        "selection": json.loads(selection_result["selection_json"]),
        "style": json.loads(style_result["style_json"]),
        "export": export_result,
    })

sys.stdout.write(json.dumps(results, ensure_ascii=False))
"""


@pytest.fixture(scope="module")
def registry() -> StyleRegistry:
    return load_style_registry(REGISTRY_PATH)


@pytest.fixture(scope="module")
def oracle_corpus() -> list[dict[str, object]]:
    completed = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            _ORACLE_RUNNER,
            *(str(path.resolve(strict=True)) for path in ORACLE_PATHS),
            json.dumps(SEED_CORPUS),
        ],
        check=False,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert isinstance(result, list)
    return result


def test_fixed_seed_corpus_matches_isolated_legacy_oracle(
    registry: StyleRegistry,
    oracle_corpus: list[dict[str, object]],
) -> None:
    for oracle in oracle_corpus:
        seed = int(oracle["seed"])
        selection = select_style(registry, seed)
        style = assemble_style(registry, selection)

        assert selection.model_dump(mode="json") == oracle["selection"]
        assert style.model_dump(
            mode="json",
            exclude={"font_family", "available_font_families"},
        ) == oracle["style"]
        assert export_compatibility(style) == oracle["export"]


def test_font_selection_is_deterministic_and_independent_of_legacy_fields(
    registry: StyleRegistry,
) -> None:
    for seed in SEED_CORPUS:
        first = assemble_style(registry, select_style(registry, seed))
        second = assemble_style(registry, select_style(registry, seed))

        assert first.font_family == second.font_family
        assert first.font_family in registry.font_families
        assert first.available_font_families == registry.font_families


def test_all_six_internal_fonts_are_reachable_without_changing_legacy_rng(
    registry: StyleRegistry,
) -> None:
    reached = {
        assemble_style(registry, select_style(registry, seed)).font_family
        for seed in range(512)
    }

    assert reached == set(registry.font_families)


def test_seed_corpus_exercises_all_41_geometry_motif_placement_pools(
    registry: StyleRegistry,
) -> None:
    reached = {
        selection.restrained_geometry_motif
        for seed in SEED_CORPUS
        if (selection := select_style(registry, seed)).restrained_geometry_motif
    }

    assert reached == set(registry.restrained_geometry_motifs)
