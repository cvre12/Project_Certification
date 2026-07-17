from __future__ import annotations

from pathlib import Path

from project_report.style.assembler import assemble_style
from project_report.style.registry import load_style_registry
from project_report.style import selector


REGISTRY_PATH = Path("assets/style/registry.json")


def test_disclaimer_roll_below_boundary_enables_first_page() -> None:
    assert selector.choose_disclaimer_mode_for_roll(0.199999) == "first_page"


def test_disclaimer_roll_at_boundary_disables_first_page() -> None:
    assert selector.choose_disclaimer_mode_for_roll(0.200000) == "none"


def test_disclaimer_mode_is_deterministic_for_fixed_seeds() -> None:
    registry = load_style_registry(REGISTRY_PATH)

    first_pass = [
        selector.select_style(registry, seed).disclaimer_mode
        for seed in range(20)
    ]
    second_pass = [
        selector.select_style(registry, seed).disclaimer_mode
        for seed in range(20)
    ]

    assert first_pass == second_pass
    assert set(first_pass) <= {"none", "first_page"}


def test_assembled_style_preserves_frozen_disclaimer_mode() -> None:
    registry = load_style_registry(REGISTRY_PATH)
    selection = selector.select_style(registry, 42)
    style = assemble_style(registry, selection)

    assert style.disclaimer_mode == selection.disclaimer_mode
