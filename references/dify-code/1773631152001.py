import json
import random


def build_title_decoration_pool(registry: dict, skeleton: str) -> list:
    allowed = registry["title_decoration_compat"][skeleton]
    weights = registry.get("title_decoration_weights") or {}
    default_weight = max(1, int(weights.get("default", 1)))
    weighted = []
    for mode in allowed:
        weight = max(1, int(weights.get(mode, default_weight)))
        weighted.extend([mode] * weight)
    return weighted


def choose_title_decoration_mode(request: dict, registry: dict, skeleton: str) -> str:
    requested = (request.get("title_decoration_mode") or "").strip()
    allowed = registry["title_decoration_compat"][skeleton]
    if requested in allowed:
        return requested
    return random.choice(build_title_decoration_pool(registry, skeleton))


def choose_subtitle_mode(subtitle_compat: dict, skeleton: str) -> str:
    available_keys = subtitle_compat[skeleton]
    enabled_keys = [key for key in available_keys if key != "none"]
    if enabled_keys and random.random() < 0.4:
        return random.choice(enabled_keys)
    return "none"


def choose_title_container_mode(registry: dict, selection: dict) -> str:
    bleed_titles = [
        "left_bleed_title",
        "top_bleed_spacing_title",
        "top_short_bleed_title",
        "top_offset_bleed_title",
        "side_short_bleed_title",
        "top_dual_bleed_title",
        "corner_bleed_title",
        "below_title_bleed_rule",
        "index_spine_bleed_title",
        "four_corner_anchor_title",
        "broken_corner_frame_title",
        "diagonal_corner_marks_title",
        "top_left_triangle_cut_title",
        "top_right_triangle_pointer_title",
        "geometric_hairline_title",
        "angled_rule_title",
        "offset_rectangle_marker_title",
    ]
    if selection["title_system"] in bleed_titles:
        return "none"
    if selection["title_surface_mode"] in ["framed_panel", "tinted_card"]:
        return random.choice(["embedded_card", "inset_panel"])
    if selection["summary_treatment"] == "summary_strip":
        return "summary_attached"
    return random.choice(["none", "none", "none", "embedded_card"])


def choose_value(request: dict, key: str, allowed_values, fallback=None) -> str:
    requested = (request.get(key) or "").strip()
    if requested and requested in allowed_values:
        return requested
    if fallback is not None:
        return fallback()
    return random.choice(allowed_values)


def choose_title_system(request: dict, registry: dict, profile: dict) -> str:
    requested = (request.get("title_style") or "").strip()
    if requested in registry["title_systems"]:
        return requested
    return random.choice(profile["titles"])


def choose_title_surface_mode(request: dict, registry: dict, skeleton: str) -> str:
    requested = (request.get("title_surface_mode") or "").strip()
    allowed = registry["title_surface_compat"][skeleton]
    colored = [value for value in allowed if value != "plain"]
    if requested == "plain":
        return "plain"
    if requested == "color":
        return random.choice(colored)
    if requested in allowed:
        return requested
    return "plain" if random.random() < 0.5 else random.choice(colored)


def choose_restrained_geometry_motif(registry: dict, title_system: str) -> str:
    blocked = set(registry["title_system_blocked_geometry_families"].get(title_system, []))
    candidates = [
        key for key in registry["restrained_geometry_motifs"]
        if registry["geometry_motif_families"][key] not in blocked
    ]
    return random.choice(candidates) if candidates else ""


def placement_alignment_affinity(placement: str) -> str:
    if placement in {
        "title_top_pair", "title_bottom_pair",
        "title_diagonal_start_end", "title_diagonal_end_start",
        "title_four_corners", "title_four_outer_corners",
    }:
        return "balanced"
    if placement.endswith("_center"):
        return "center"
    if placement.endswith("_start") or placement.endswith("_start_corner"):
        return "start"
    if placement.endswith("_end") or placement.endswith("_end_corner"):
        return "end"
    return "balanced"


def placement_alignment_multiplier(placement: str, alignment: str) -> int:
    affinity = placement_alignment_affinity(placement)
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


def choose_restrained_geometry_placement(
    registry: dict,
    motif: str,
    alignment: str,
) -> str:
    weighted_pool = registry["geometry_motif_placement_pools"].get(motif) or {}
    candidates = []
    for placement, base_weight in weighted_pool.items():
        multiplier = placement_alignment_multiplier(placement, alignment)
        candidates.extend([placement] * max(1, int(base_weight)) * multiplier)
    return random.choice(candidates) if candidates else ""


def main(style_request_json: str) -> dict:
    request = json.loads(style_request_json)
    registry = request["registry"]
    skeleton = request["skeleton"]
    profile = registry["skeleton_profiles"][skeleton]

    title_system = choose_title_system(request, registry, profile)
    selection = {
        "skeleton": skeleton,
        "style_override": request.get("style_override", ""),
        "title_style_override": (request.get("title_style") or "").strip(),
        "title_system": title_system,
        "section_opening": choose_value(request, "section_opening", profile["sections"]),
        "section_shell": choose_value(request, "section_shell", profile["section_shells"]),
        "cover_layout": choose_value(request, "cover_layout", profile["covers"]),
        "summary_treatment": choose_value(request, "summary_treatment", profile["summaries"]),
        "divider_system": choose_value(request, "divider_system", profile["dividers"]),
        "list_treatment": choose_value(request, "list_treatment", profile["lists"]),
        "table_style": choose_value(request, "table_style", profile["tables"]),
        "spacing_rhythm": choose_value(request, "spacing_rhythm", profile["rhythms"]),
        "typography_mode": choose_value(request, "typography_mode", profile["typographies"]),
        "palette_name": choose_value(request, "palette_name", profile["palettes"]),
        "body_column_mode": choose_value(request, "body_column_mode", ["single_column", "double_column"], lambda: random.choice(["single_column", "double_column"])),
        "title_decoration_mode": choose_title_decoration_mode(request, registry, skeleton),
        "subtitle_mode": choose_value(
            request,
            "subtitle_mode",
            registry["subtitle_compat"][skeleton],
            lambda: choose_subtitle_mode(registry["subtitle_compat"], skeleton),
        ),
        "title_scale_mode": choose_value(
            request, "title_scale_mode", registry["title_scale_compat"][skeleton]
        ),
        "title_alignment_mode": choose_value(
            request, "title_alignment_mode", registry["title_alignment_compat"][skeleton]
        ),
        "title_surface_mode": choose_title_surface_mode(request, registry, skeleton),
        "cover_frame_mode": choose_value(
            request, "cover_frame_mode", registry["cover_frame_compat"][skeleton]
        ),
        "title_accent_mode": choose_value(
            request, "title_accent_mode", registry["title_accent_compat"][skeleton]
        ),
        "title_case_mode": choose_value(
            request, "title_case_mode", registry["title_case_compat"][skeleton]
        ),
    }

    rhythm = selection.get("spacing_rhythm")
    if rhythm not in registry["page_side_margin_compat"]:
        rhythm = "balanced"
    selection["spacing_rhythm"] = rhythm
    compatible_margins = registry["page_side_margin_compat"].get(rhythm) or ["14mm"]
    selection["page_side_margin"] = random.choice(compatible_margins)

    requested_container = (request.get("title_container_mode") or "").strip()
    if requested_container in registry["title_container_modes"]:
        selection["title_container_mode"] = requested_container
    else:
        selection["title_container_mode"] = choose_title_container_mode(registry, selection)

    bleed_title_constraints = {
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
    if selection["title_system"] in bleed_title_constraints:
        independent_surface = selection["title_surface_mode"]
        independent_decoration = selection["title_decoration_mode"]
        independent_accent = selection["title_accent_mode"]
        selection.update(bleed_title_constraints[selection["title_system"]])
        selection["title_surface_mode"] = independent_surface
        selection["title_decoration_mode"] = independent_decoration
        selection["title_accent_mode"] = independent_accent

    if selection["title_decoration_mode"] == "restrained_geometry":
        selection["restrained_geometry_motif"] = choose_restrained_geometry_motif(
            registry, selection["title_system"]
        )
        selection["restrained_geometry_placement"] = choose_restrained_geometry_placement(
            registry,
            selection["restrained_geometry_motif"],
            selection["title_alignment_mode"],
        )
    else:
        selection["restrained_geometry_motif"] = ""
        selection["restrained_geometry_placement"] = ""

    return {
        "skeleton": skeleton,
        "selection_json": json.dumps(selection, ensure_ascii=False),
        "style_request_json": style_request_json,
    }