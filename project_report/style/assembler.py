from __future__ import annotations

import hashlib
import random
from math import prod
from typing import Any

from project_report.style.models import StyleRegistry, StyleSelection, StyleSpec


def _hex_to_rgb(value: str) -> tuple[float, float, float]:
    color = (value or "").strip().lstrip("#")
    if len(color) == 3:
        color = "".join(character * 2 for character in color)
    if len(color) != 6:
        raise ValueError(f"Unsupported hex color: {value}")
    return tuple(int(color[index:index + 2], 16) / 255 for index in (0, 2, 4))


def _relative_luminance(value: str) -> float:
    channels = [
        channel / 12.92
        if channel <= 0.04045
        else ((channel + 0.055) / 1.055) ** 2.4
        for channel in _hex_to_rgb(value)
    ]
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast_ratio(foreground: str, background: str) -> float:
    first = _relative_luminance(foreground)
    second = _relative_luminance(background)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


def _resolve_plain_title_foreground(palette: dict[str, str]) -> str:
    background = palette.get("neutral_bg", "#FFFFFF")
    candidates = (
        palette.get("primary"),
        palette.get("accent"),
        palette.get("title_fg"),
        "#10233A",
    )
    for candidate in candidates:
        if candidate and _contrast_ratio(candidate, background) >= 4.5:
            return candidate
    return "#10233A"


def _resolve_palette(
    registry: StyleRegistry,
    palette_name: str,
    title_surface_mode: str,
) -> dict[str, str]:
    palette = dict(registry.palettes[palette_name])
    raw = registry.raw_compatibility
    if title_surface_mode == "plain":
        palette["title_fg"] = _resolve_plain_title_foreground(palette)
    elif raw["surface_title_fg_overrides"].get(title_surface_mode) == "auto":
        dark_primary = any(
            palette["primary"].startswith(prefix)
            for prefix in ("#1", "#2", "#3", "#4", "#5")
        )
        palette["title_fg"] = "#FFFFFF" if dark_primary else "#10233A"
    return palette


def _calculate_total_combinations(registry: StyleRegistry) -> int:
    raw = registry.raw_compatibility
    total = 0
    for name, profile in registry.skeleton_profiles.items():
        total += prod(
            (
                len(profile.titles),
                len(profile.sections),
                len(profile.section_shells),
                len(profile.covers),
                len(profile.summaries),
                len(profile.dividers),
                len(profile.lists),
                len(profile.tables),
                sum(
                    len(raw["page_side_margin_compat"].get(rhythm, ("14mm",)))
                    for rhythm in profile.rhythms
                ),
                len(profile.typographies),
                len(profile.palettes),
                len(raw["title_decoration_compat"][name]),
                len(raw["subtitle_compat"][name]),
                len(raw["title_scale_compat"][name]),
                len(raw["title_alignment_compat"][name]),
                len(raw["title_surface_compat"][name]),
                len(raw["cover_frame_compat"][name]),
                len(raw["title_accent_compat"][name]),
                len(raw["title_case_compat"][name]),
            )
        )
    return total


def _compose_title_guidance(
    registry: StyleRegistry,
    selection: StyleSelection,
) -> str:
    raw = registry.raw_compatibility
    return " ".join(
        (
            registry.title_systems[selection.title_system],
            registry.title_decoration_modes[selection.title_decoration_mode],
            registry.restrained_geometry_motifs.get(selection.restrained_geometry_motif, ""),
            raw["geometry_placement_guidance"].get(selection.restrained_geometry_placement, ""),
            registry.subtitle_modes[selection.subtitle_mode],
            raw["title_scale_modes"][selection.title_scale_mode],
            raw["title_alignment_modes"][selection.title_alignment_mode],
            raw["title_surface_modes"][selection.title_surface_mode],
            raw["title_container_modes"][selection.title_container_mode],
            raw["title_accent_modes"][selection.title_accent_mode],
            raw["title_case_modes"][selection.title_case_mode],
            "The opening/title treatment must be visibly distinct from a generic centered hero block. Keep it in normal flow and printable.",
        )
    )


def _compose_cover_guidance(
    registry: StyleRegistry,
    selection: StyleSelection,
) -> str:
    raw = registry.raw_compatibility
    return " ".join(
        (
            registry.cover_layouts[selection.cover_layout],
            raw["cover_frame_modes"][selection.cover_frame_mode],
            "The cover composition must create a visibly different first-screen impression before the body begins.",
        )
    )


def _compose_page_geometry_guidance(margin: str) -> str:
    return (
        f"Use exactly {margin} for left and right body-safe spacing. "
        "Use an A4 page shell exactly 210mm wide and global border-box sizing. "
        "Keep title text, body text, tables, lists, summaries, and sections inside the safe area. "
        "A full-bleed title surface may span only the 210mm page shell. "
        "Keep screen and print content width, safe-area padding, typography, columns, and table geometry identical. "
        "Do not reselect, infer, convert, or override the selected margin."
    )


def _select_font_family(seed: int, families: tuple[str, ...]) -> str:
    digest = hashlib.sha256(f"project-report-font:{seed}".encode("ascii")).digest()
    rng = random.Random(int.from_bytes(digest, byteorder="big"))
    return rng.choice(families)


def assemble_style(
    registry: StyleRegistry,
    selection: StyleSelection,
) -> StyleSpec:
    """Assemble all legacy guidance plus an internal deterministic font."""

    raw = registry.raw_compatibility
    profile = registry.skeleton_profiles[selection.skeleton]
    palette = _resolve_palette(
        registry,
        selection.palette_name,
        selection.title_surface_mode,
    )
    margin = selection.page_side_margin
    if margin not in registry.page_side_margins:
        margin = "14mm"

    style: dict[str, Any] = {
        "skeleton": selection.skeleton,
        "skeleton_guidance": profile.guidance,
        "title_system": selection.title_system,
        "title_guidance": _compose_title_guidance(registry, selection),
        "title_decoration_mode": selection.title_decoration_mode,
        "title_decoration_guidance": registry.title_decoration_modes[selection.title_decoration_mode],
        "restrained_geometry_motif": selection.restrained_geometry_motif,
        "restrained_geometry_guidance": registry.restrained_geometry_motifs.get(selection.restrained_geometry_motif, ""),
        "restrained_geometry_placement": selection.restrained_geometry_placement,
        "restrained_geometry_placement_guidance": raw["geometry_placement_guidance"].get(selection.restrained_geometry_placement, ""),
        "subtitle_mode": selection.subtitle_mode,
        "subtitle_guidance": registry.subtitle_modes[selection.subtitle_mode],
        "title_scale_mode": selection.title_scale_mode,
        "title_scale_guidance": raw["title_scale_modes"][selection.title_scale_mode],
        "title_alignment_mode": selection.title_alignment_mode,
        "title_alignment_guidance": raw["title_alignment_modes"][selection.title_alignment_mode],
        "title_surface_mode": selection.title_surface_mode,
        "title_surface_guidance": raw["title_surface_modes"][selection.title_surface_mode],
        "title_container_mode": selection.title_container_mode,
        "title_container_guidance": raw["title_container_modes"][selection.title_container_mode],
        "title_accent_mode": selection.title_accent_mode,
        "title_accent_guidance": raw["title_accent_modes"][selection.title_accent_mode],
        "title_case_mode": selection.title_case_mode,
        "title_case_guidance": raw["title_case_modes"][selection.title_case_mode],
        "section_opening": selection.section_opening,
        "section_guidance": registry.section_openings[selection.section_opening],
        "section_shell": selection.section_shell,
        "section_shell_guidance": registry.section_shells[selection.section_shell],
        "cover_layout": selection.cover_layout,
        "cover_guidance": _compose_cover_guidance(registry, selection),
        "cover_frame_mode": selection.cover_frame_mode,
        "cover_frame_guidance": raw["cover_frame_modes"][selection.cover_frame_mode],
        "summary_treatment": selection.summary_treatment,
        "summary_guidance": registry.summary_treatments[selection.summary_treatment],
        "divider_system": selection.divider_system,
        "divider_guidance": registry.divider_systems[selection.divider_system],
        "list_treatment": selection.list_treatment,
        "list_guidance": registry.list_treatments[selection.list_treatment],
        "table_style": selection.table_style,
        "table_guidance": registry.table_styles[selection.table_style],
        "spacing_rhythm": selection.spacing_rhythm,
        "rhythm_guidance": registry.spacing_rhythms[selection.spacing_rhythm],
        "page_side_margin": margin,
        "page_geometry_guidance": _compose_page_geometry_guidance(margin),
        "typography_mode": selection.typography_mode,
        "typography_guidance": registry.typography_modes[selection.typography_mode],
        "palette_name": selection.palette_name,
        "body_column_mode": selection.body_column_mode,
        "primary": palette["primary"],
        "secondary": palette["secondary"],
        "accent": palette["accent"],
        "neutral_bg": palette["neutral_bg"],
        "title_fg": palette["title_fg"],
        "toc_policy": profile.toc_policy,
        "page_number_mode": selection.page_number_mode,
        "disclaimer_mode": selection.disclaimer_mode,
    }
    style["style_id"] = "|".join(str(style[field]) for field in registry.style_id_fields)
    style["total_combinations"] = str(_calculate_total_combinations(registry))
    style["font_family"] = _select_font_family(
        selection.source_seed,
        registry.font_families,
    )
    style["available_font_families"] = registry.font_families
    return StyleSpec.model_validate(style)
