from __future__ import annotations

from pathlib import Path

from project_report.style.assembler import assemble_style
from project_report.style.registry import load_style_registry
from project_report.style import selector


REGISTRY_PATH = Path("assets/style/registry.json")
LEGACY_SELECTION_FIELDS = (
    "skeleton",
    "style_override",
    "title_style_override",
    "title_system",
    "section_opening",
    "section_shell",
    "cover_layout",
    "summary_treatment",
    "divider_system",
    "list_treatment",
    "table_style",
    "spacing_rhythm",
    "typography_mode",
    "palette_name",
    "body_column_mode",
    "title_decoration_mode",
    "subtitle_mode",
    "title_scale_mode",
    "title_alignment_mode",
    "title_surface_mode",
    "cover_frame_mode",
    "title_accent_mode",
    "title_case_mode",
    "page_side_margin",
    "title_container_mode",
    "restrained_geometry_motif",
    "restrained_geometry_placement",
)


def test_enable_roll_below_boundary_enables_page_numbers() -> None:
    assert (
        selector.choose_page_number_mode_for_rolls(
            enable_roll=0.399999,
            placement_roll=0.0,
        )
        == "bottom_center"
    )


def test_enable_roll_at_boundary_disables_page_numbers() -> None:
    assert (
        selector.choose_page_number_mode_for_rolls(
            enable_roll=0.400000,
            placement_roll=0.0,
        )
        == "none"
    )


def test_placement_roll_below_boundary_selects_bottom_center() -> None:
    assert (
        selector.choose_page_number_mode_for_rolls(
            enable_roll=0.0,
            placement_roll=0.499999,
        )
        == "bottom_center"
    )


def test_placement_roll_at_boundary_selects_bottom_right() -> None:
    assert (
        selector.choose_page_number_mode_for_rolls(
            enable_roll=0.0,
            placement_roll=0.500000,
        )
        == "bottom_right"
    )


def test_page_number_mode_is_deterministic_for_fixed_seeds() -> None:
    registry = load_style_registry(REGISTRY_PATH)

    first_pass = [
        selector.select_style(registry, seed).page_number_mode
        for seed in range(20)
    ]
    second_pass = [
        selector.select_style(registry, seed).page_number_mode
        for seed in range(20)
    ]

    assert first_pass == second_pass
    assert set(first_pass) <= {"none", "bottom_center", "bottom_right"}


def test_page_number_mode_does_not_change_legacy_style_selection_fields() -> None:
    registry = load_style_registry(REGISTRY_PATH)

    for seed in (0, 1, 2, 3, 10, 42, 99, 1024):
        selection = selector.select_style(registry, seed)
        legacy_snapshot = {
            field: getattr(selection, field)
            for field in LEGACY_SELECTION_FIELDS
        }

        assert selection.page_number_mode in {
            "none",
            "bottom_center",
            "bottom_right",
        }
        assert {
            field: getattr(selection, field)
            for field in LEGACY_SELECTION_FIELDS
        } == legacy_snapshot


def test_assembled_style_preserves_frozen_page_number_mode() -> None:
    registry = load_style_registry(REGISTRY_PATH)
    selection = selector.select_style(registry, 42)
    style = assemble_style(registry, selection)

    assert style.page_number_mode == selection.page_number_mode
    assert style.style_id == "|".join(
        str(getattr(style, field)) for field in registry.style_id_fields
    )
    assert len(style.style_id.split("|")) == 24
