import importlib.util
import json
import random
from pathlib import Path

import pytest
from pydantic import ValidationError

from project_report.style.migrate import migrate_style_registry
from project_report.style.models import StyleRegistry
from project_report.style.registry import load_style_registry


ORACLE_PATH = Path("references/dify-code/1773631151001.py")
REGISTRY_PATH = Path("assets/style/registry.json")
FONT_FAMILIES = (
    "Times New Roman",
    "Arial",
    "Calibri",
    "Computer Modern",
    "New Computer Modern",
    "Georgia",
)
STYLE_ID_FIELDS = (
    "skeleton",
    "cover_layout",
    "cover_frame_mode",
    "title_system",
    "title_decoration_mode",
    "restrained_geometry_motif",
    "restrained_geometry_placement",
    "subtitle_mode",
    "title_scale_mode",
    "title_alignment_mode",
    "title_surface_mode",
    "title_container_mode",
    "title_accent_mode",
    "title_case_mode",
    "section_opening",
    "section_shell",
    "summary_treatment",
    "divider_system",
    "list_treatment",
    "table_style",
    "spacing_rhythm",
    "page_side_margin",
    "typography_mode",
    "palette_name",
)
PUBLIC_OUTPUT_FIELDS = (
    "skeleton",
    "skeleton_guidance",
    "title_system",
    "title_guidance",
    "title_decoration_mode",
    "title_decoration_guidance",
    "restrained_geometry_motif",
    "restrained_geometry_guidance",
    "restrained_geometry_placement",
    "restrained_geometry_placement_guidance",
    "subtitle_mode",
    "subtitle_guidance",
    "title_scale_mode",
    "title_scale_guidance",
    "title_alignment_mode",
    "title_alignment_guidance",
    "title_surface_mode",
    "title_surface_guidance",
    "title_accent_mode",
    "title_accent_guidance",
    "title_case_mode",
    "title_case_guidance",
    "section_opening",
    "section_guidance",
    "section_shell",
    "section_shell_guidance",
    "cover_layout",
    "cover_guidance",
    "cover_frame_mode",
    "cover_frame_guidance",
    "summary_treatment",
    "summary_guidance",
    "divider_system",
    "divider_guidance",
    "list_treatment",
    "list_guidance",
    "table_style",
    "table_guidance",
    "spacing_rhythm",
    "rhythm_guidance",
    "page_side_margin",
    "page_geometry_guidance",
    "typography_mode",
    "typography_guidance",
    "palette_name",
    "primary",
    "secondary",
    "accent",
    "neutral_bg",
    "title_fg",
    "toc_policy",
)
TYPED_ORACLE_FIELDS = (
    "title_systems",
    "section_openings",
    "section_shells",
    "cover_layouts",
    "summary_treatments",
    "divider_systems",
    "list_treatments",
    "table_styles",
    "spacing_rhythms",
    "page_side_margins",
    "typography_modes",
    "title_decoration_modes",
    "restrained_geometry_motifs",
    "subtitle_modes",
    "palettes",
    "skeleton_profiles",
)


@pytest.fixture(scope="module")
def registry() -> StyleRegistry:
    return load_style_registry(REGISTRY_PATH)


def _oracle_payload() -> dict[str, object]:
    spec = importlib.util.spec_from_file_location("_style_registry_oracle", ORACLE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.main()
    return json.loads(result["style_request_json"])


def test_style_registry_counts(registry: StyleRegistry) -> None:
    assert len(registry.skeleton_profiles) == 10
    assert len(registry.title_systems) == 29
    assert len(registry.cover_layouts) == 12
    assert len(registry.palettes) == 94
    assert len(registry.restrained_geometry_motifs) == 41
    assert len(registry.subtitle_modes) == 32
    assert len(registry.page_side_margins) == 7
    assert registry.font_families == FONT_FAMILIES
    assert len(registry.style_id_fields) == 24
    assert len(registry.public_output_fields) == 51


def test_registry_preserves_exact_field_order(registry: StyleRegistry) -> None:
    assert registry.style_id_fields == STYLE_ID_FIELDS
    assert registry.public_output_fields == PUBLIC_OUTPUT_FIELDS


def test_registry_preserves_all_oracle_values_and_mapping_order(
    registry: StyleRegistry,
) -> None:
    payload = _oracle_payload()
    oracle_registry = payload["registry"]
    assert isinstance(oracle_registry, dict)

    dumped = registry.model_dump(mode="json")
    for field in TYPED_ORACLE_FIELDS:
        assert list(dumped[field]) == list(oracle_registry[field])
        assert dumped[field] == oracle_registry[field]

    expected_compatibility = {
        key: value
        for key, value in oracle_registry.items()
        if key not in TYPED_ORACLE_FIELDS
    }
    assert list(registry.raw_compatibility) == list(expected_compatibility)
    assert dumped["raw_compatibility"] == expected_compatibility


def test_registry_is_deeply_immutable(registry: StyleRegistry) -> None:
    with pytest.raises(TypeError, match="immutable"):
        registry.title_systems["new"] = "not allowed"
    with pytest.raises(TypeError, match="immutable"):
        registry.palettes["navy_ice"]["primary"] = "#000000"
    with pytest.raises(ValidationError, match="frozen"):
        registry.font_families = ("Other",)


def test_migration_is_byte_stable_and_matches_committed_asset(
    tmp_path: Path,
) -> None:
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"

    migrate_style_registry(ORACLE_PATH, first)
    migrate_style_registry(ORACLE_PATH, second)

    assert first.read_bytes() == second.read_bytes()
    assert first.read_bytes() == REGISTRY_PATH.read_bytes()


def test_migration_executes_oracle_outside_current_random_state(
    tmp_path: Path,
) -> None:
    random.seed(9173)
    expected_next_value = random.random()
    random.seed(9173)

    migrate_style_registry(ORACLE_PATH, tmp_path / "registry.json")

    assert random.random() == expected_next_value
