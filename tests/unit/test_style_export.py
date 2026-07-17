from __future__ import annotations

import json
from pathlib import Path

import pytest

from project_report.style.assembler import assemble_style
from project_report.style.exporter import (
    PUBLIC_OUTPUT_FIELDS,
    CompatibilityExport,
    export_compatibility,
)
from project_report.style.models import StyleRegistry, StyleSpec
from project_report.style.registry import load_style_registry
from project_report.style.selector import select_style


REGISTRY_PATH = Path("assets/style/registry.json")
EXPECTED_EXPORT_FIELDS = PUBLIC_OUTPUT_FIELDS + (
    "style_id",
    "style_json",
    "total_combinations",
)


@pytest.fixture(scope="module")
def registry() -> StyleRegistry:
    return load_style_registry(REGISTRY_PATH)


@pytest.fixture(scope="module")
def style_spec(registry: StyleRegistry) -> StyleSpec:
    return assemble_style(registry, select_style(registry, seed=42))


def test_compatibility_export_has_exact_original_55_outputs(
    style_spec: StyleSpec,
) -> None:
    exported = export_compatibility(style_spec)

    assert isinstance(exported, CompatibilityExport)
    assert len(PUBLIC_OUTPUT_FIELDS) == 52
    assert len(exported) == 55
    assert tuple(exported) == EXPECTED_EXPORT_FIELDS
    assert all(isinstance(value, str) for value in exported.values())
    assert exported["style_id"] == style_spec.style_id
    assert exported["total_combinations"] == "166294726907904"


def test_title_container_remains_internal_but_is_not_a_direct_export_field(
    style_spec: StyleSpec,
) -> None:
    exported = export_compatibility(style_spec)

    assert style_spec.title_container_mode
    assert style_spec.title_container_guidance
    assert "title_container_mode" not in exported
    assert "title_container_guidance" not in exported
    serialized_style = json.loads(exported["style_json"])
    assert serialized_style["title_container_mode"] == style_spec.title_container_mode
    assert (
        serialized_style["title_container_guidance"]
        == style_spec.title_container_guidance
    )


def test_font_is_internal_and_legacy_export_is_unchanged(
    style_spec: StyleSpec,
) -> None:
    exported = export_compatibility(style_spec)
    serialized_style = json.loads(exported["style_json"])

    assert style_spec.font_family in style_spec.available_font_families
    assert "font_family" not in exported
    assert "available_font_families" not in exported
    assert "font_family" not in serialized_style
    assert "available_font_families" not in serialized_style


def test_page_number_mode_is_serialized_but_not_a_direct_legacy_export_field(
    style_spec: StyleSpec,
) -> None:
    exported = export_compatibility(style_spec)
    serialized_style = json.loads(exported["style_json"])

    assert style_spec.page_number_mode in {
        "none",
        "bottom_center",
        "bottom_right",
    }
    assert "page_number_mode" not in exported
    assert serialized_style["page_number_mode"] == style_spec.page_number_mode
    assert tuple(exported) == EXPECTED_EXPORT_FIELDS
    assert len(exported) == 55


def test_style_id_contains_the_original_24_fields_in_registry_order(
    registry: StyleRegistry,
    style_spec: StyleSpec,
) -> None:
    expected = "|".join(
        str(getattr(style_spec, field)) for field in registry.style_id_fields
    )

    assert len(registry.style_id_fields) == 24
    assert style_spec.style_id == expected
    assert len(style_spec.style_id.split("|")) == 24
