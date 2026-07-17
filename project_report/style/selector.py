from __future__ import annotations

import hashlib
import random
from collections.abc import Mapping, Sequence
from typing import Any

from project_report.style.models import StyleRegistry, StyleSelection


BLEED_TITLE_CONSTRAINTS: dict[str, dict[str, str]] = {
    "top_short_bleed_title": {"cover_layout": "top_ribbon_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "hairline"},
    "top_offset_bleed_title": {"cover_layout": "asym_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "accent_ticks"},
    "side_short_bleed_title": {"cover_layout": "left_spine_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "hairline"},
    "top_dual_bleed_title": {"cover_layout": "layered_band_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "hairline"},
    "corner_bleed_title": {"cover_layout": "asym_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "accent_ticks"},
    "below_title_bleed_rule": {"cover_layout": "narrow_column_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "underline_rule", "title_accent_mode": "divider_accent", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "hairline"},
    "index_spine_bleed_title": {"cover_layout": "left_spine_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "label_rules"},
    "four_corner_anchor_title": {"cover_layout": "asym_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "accent_ticks"},
    "broken_corner_frame_title": {"cover_layout": "asym_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "corner_brackets", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "hairline"},
    "diagonal_corner_marks_title": {"cover_layout": "asym_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "accent_ticks"},
    "top_left_triangle_cut_title": {"cover_layout": "asym_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "accent_ticks"},
    "top_right_triangle_pointer_title": {"cover_layout": "asym_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "accent_ticks"},
    "geometric_hairline_title": {"cover_layout": "narrow_column_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "underline_rule", "title_accent_mode": "divider_accent", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "hairline"},
    "angled_rule_title": {"cover_layout": "narrow_column_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "underline_rule", "title_accent_mode": "divider_accent", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "hairline"},
    "offset_rectangle_marker_title": {"cover_layout": "asym_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "accent_ticks"},
    "left_bleed_title": {"cover_layout": "left_spine_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "hairline"},
    "top_bleed_spacing_title": {"cover_layout": "top_ribbon_cover", "cover_frame_mode": "none", "title_surface_mode": "plain", "title_decoration_mode": "none", "title_accent_mode": "none", "title_container_mode": "none", "section_shell": "pure_flow", "summary_treatment": "none", "divider_system": "hairline"},
}


def _choice(rng: random.Random, values: Sequence[str]) -> str:
    return rng.choice(values)


def choose_page_number_mode_for_rolls(
    *,
    enable_roll: float,
    placement_roll: float,
) -> str:
    """Map deterministic rolls to the frozen page-number mode.

    Boundary semantics are intentionally strict: values exactly at the
    threshold move to the upper bucket.
    """

    if enable_roll < 0.40:
        if placement_roll < 0.50:
            return "bottom_center"
        return "bottom_right"
    return "none"


def _choose_page_number_mode(seed: int) -> str:
    digest = hashlib.sha256(
        f"project-report-style/page-number/v1:{seed}".encode("ascii")
    ).digest()
    rng = random.Random(int.from_bytes(digest, byteorder="big"))
    return choose_page_number_mode_for_rolls(
        enable_roll=rng.random(),
        placement_roll=rng.random(),
    )


def choose_disclaimer_mode_for_roll(enable_roll: float) -> str:
    if enable_roll < 0.20:
        return "first_page"
    return "none"


def _choose_disclaimer_mode(seed: int) -> str:
    digest = hashlib.sha256(
        f"project-report-style/disclaimer/v1:{seed}".encode("ascii")
    ).digest()
    rng = random.Random(int.from_bytes(digest, byteorder="big"))
    return choose_disclaimer_mode_for_roll(rng.random())


def _choose_title_decoration_mode(
    rng: random.Random,
    raw: Mapping[str, Any],
    skeleton: str,
) -> str:
    allowed = raw["title_decoration_compat"][skeleton]
    weights = raw.get("title_decoration_weights") or {}
    default_weight = max(1, int(weights.get("default", 1)))
    weighted: list[str] = []
    for mode in allowed:
        weight = max(1, int(weights.get(mode, default_weight)))
        weighted.extend([mode] * weight)
    return _choice(rng, weighted)


def _choose_subtitle_mode(
    rng: random.Random,
    subtitle_compat: Mapping[str, Sequence[str]],
    skeleton: str,
) -> str:
    enabled = [key for key in subtitle_compat[skeleton] if key != "none"]
    if enabled and rng.random() < 0.4:
        return _choice(rng, enabled)
    return "none"


def _choose_title_surface_mode(
    rng: random.Random,
    title_surface_compat: Mapping[str, Sequence[str]],
    skeleton: str,
) -> str:
    allowed = title_surface_compat[skeleton]
    colored = [value for value in allowed if value != "plain"]
    return "plain" if rng.random() < 0.5 else _choice(rng, colored)


def _choose_title_container_mode(
    rng: random.Random,
    selection: Mapping[str, str],
) -> str:
    if selection["title_system"] in BLEED_TITLE_CONSTRAINTS:
        return "none"
    if selection["title_surface_mode"] in {"framed_panel", "tinted_card"}:
        return _choice(rng, ("embedded_card", "inset_panel"))
    if selection["summary_treatment"] == "summary_strip":
        return "summary_attached"
    return _choice(rng, ("none", "none", "none", "embedded_card"))


def _placement_alignment_affinity(placement: str) -> str:
    if placement in {
        "title_top_pair",
        "title_bottom_pair",
        "title_diagonal_start_end",
        "title_diagonal_end_start",
        "title_four_corners",
        "title_four_outer_corners",
    }:
        return "balanced"
    if placement.endswith("_center"):
        return "center"
    if placement.endswith("_start") or placement.endswith("_start_corner"):
        return "start"
    if placement.endswith("_end") or placement.endswith("_end_corner"):
        return "end"
    return "balanced"


def _placement_alignment_multiplier(placement: str, alignment: str) -> int:
    affinity = _placement_alignment_affinity(placement)
    if alignment == "centered":
        return 3 if affinity == "center" else 1
    if alignment in {"left", "narrow_column"}:
        if affinity == "start":
            return 3
        if affinity == "center":
            return 2
        return 1
    if alignment == "offset_left":
        if affinity == "end":
            return 3
        if affinity == "center":
            return 2
        return 1
    if alignment == "split":
        return 2 if affinity in {"start", "end"} else 1
    return 1


def _choose_geometry_motif(
    rng: random.Random,
    registry: StyleRegistry,
    title_system: str,
) -> str:
    raw = registry.raw_compatibility
    blocked = set(raw["title_system_blocked_geometry_families"].get(title_system, ()))
    candidates = [
        key
        for key in registry.restrained_geometry_motifs
        if raw["geometry_motif_families"][key] not in blocked
    ]
    return _choice(rng, candidates) if candidates else ""


def _choose_geometry_placement(
    rng: random.Random,
    raw: Mapping[str, Any],
    motif: str,
    alignment: str,
) -> str:
    weighted_pool = raw["geometry_motif_placement_pools"].get(motif) or {}
    candidates: list[str] = []
    for placement, base_weight in weighted_pool.items():
        multiplier = _placement_alignment_multiplier(placement, alignment)
        candidates.extend([placement] * max(1, int(base_weight)) * multiplier)
    return _choice(rng, candidates) if candidates else ""


def select_style(registry: StyleRegistry, seed: int) -> StyleSelection:
    """Reproduce the Dify selector using a task-local deterministic RNG."""

    rng = random.Random(seed)
    raw = registry.raw_compatibility
    skeleton = _choice(rng, tuple(registry.skeleton_profiles))
    profile = registry.skeleton_profiles[skeleton]
    selection: dict[str, str] = {
        "skeleton": skeleton,
        "style_override": "",
        "title_style_override": "",
        "title_system": _choice(rng, profile.titles),
        "section_opening": _choice(rng, profile.sections),
        "section_shell": _choice(rng, profile.section_shells),
        "cover_layout": _choice(rng, profile.covers),
        "summary_treatment": _choice(rng, profile.summaries),
        "divider_system": _choice(rng, profile.dividers),
        "list_treatment": _choice(rng, profile.lists),
        "table_style": _choice(rng, profile.tables),
        "spacing_rhythm": _choice(rng, profile.rhythms),
        "typography_mode": _choice(rng, profile.typographies),
        "palette_name": _choice(rng, profile.palettes),
        "body_column_mode": _choice(rng, ("single_column", "double_column")),
        "title_decoration_mode": _choose_title_decoration_mode(rng, raw, skeleton),
        "subtitle_mode": _choose_subtitle_mode(rng, raw["subtitle_compat"], skeleton),
        "title_scale_mode": _choice(rng, raw["title_scale_compat"][skeleton]),
        "title_alignment_mode": _choice(rng, raw["title_alignment_compat"][skeleton]),
        "title_surface_mode": _choose_title_surface_mode(rng, raw["title_surface_compat"], skeleton),
        "cover_frame_mode": _choice(rng, raw["cover_frame_compat"][skeleton]),
        "title_accent_mode": _choice(rng, raw["title_accent_compat"][skeleton]),
        "title_case_mode": _choice(rng, raw["title_case_compat"][skeleton]),
    }

    rhythm = selection["spacing_rhythm"]
    if rhythm not in raw["page_side_margin_compat"]:
        rhythm = "balanced"
    selection["spacing_rhythm"] = rhythm
    margins = raw["page_side_margin_compat"].get(rhythm) or ("14mm",)
    selection["page_side_margin"] = _choice(rng, margins)
    selection["title_container_mode"] = _choose_title_container_mode(rng, selection)

    constraints = BLEED_TITLE_CONSTRAINTS.get(selection["title_system"])
    if constraints is not None:
        independent_surface = selection["title_surface_mode"]
        independent_decoration = selection["title_decoration_mode"]
        independent_accent = selection["title_accent_mode"]
        selection.update(constraints)
        selection["title_surface_mode"] = independent_surface
        selection["title_decoration_mode"] = independent_decoration
        selection["title_accent_mode"] = independent_accent

    if selection["title_decoration_mode"] == "restrained_geometry":
        motif = _choose_geometry_motif(rng, registry, selection["title_system"])
        placement = _choose_geometry_placement(
            rng,
            raw,
            motif,
            selection["title_alignment_mode"],
        )
    else:
        motif = ""
        placement = ""
    selection["restrained_geometry_motif"] = motif
    selection["restrained_geometry_placement"] = placement
    selection["page_number_mode"] = _choose_page_number_mode(seed)
    selection["disclaimer_mode"] = _choose_disclaimer_mode(seed)

    return StyleSelection.model_validate({**selection, "source_seed": seed})
