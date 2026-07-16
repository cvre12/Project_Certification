
import json
from math import prod


def calculate_total_combinations(registry: dict) -> int:
    total = 0
    for name, profile in registry["skeleton_profiles"].items():
        total += prod([
            len(profile["titles"]), len(profile["sections"]), len(profile["section_shells"]),
            len(profile["covers"]), len(profile["summaries"]), len(profile["dividers"]),
            len(profile["lists"]), len(profile["tables"]),
            sum(len(registry["page_side_margin_compat"].get(rhythm, ["14mm"])) for rhythm in profile["rhythms"]),
            len(profile["typographies"]), len(profile["palettes"]),
            len(registry["title_decoration_compat"][name]), len(registry["subtitle_compat"][name]),
            len(registry["title_scale_compat"][name]), len(registry["title_alignment_compat"][name]),
            len(registry["title_surface_compat"][name]), len(registry["cover_frame_compat"][name]),
            len(registry["title_accent_compat"][name]), len(registry["title_case_compat"][name]),
        ])
    return total


def hex_to_rgb(value: str):
    color = (value or "").strip().lstrip("#")
    if len(color) == 3:
        color = "".join(ch * 2 for ch in color)
    if len(color) != 6:
        raise ValueError(f"Unsupported hex color: {value}")
    return tuple(int(color[index:index + 2], 16) / 255 for index in (0, 2, 4))


def relative_luminance(value: str) -> float:
    channels = []
    for channel in hex_to_rgb(value):
        channels.append(
            channel / 12.92
            if channel <= 0.04045
            else ((channel + 0.055) / 1.055) ** 2.4
        )
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(foreground: str, background: str) -> float:
    first = relative_luminance(foreground)
    second = relative_luminance(background)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


def resolve_plain_title_foreground(palette: dict) -> str:
    background = palette.get("neutral_bg", "#FFFFFF")
    candidates = [
        palette.get("primary"),
        palette.get("accent"),
        palette.get("title_fg"),
        "#10233A",
    ]
    for candidate in candidates:
        if candidate and contrast_ratio(candidate, background) >= 4.5:
            return candidate
    return "#10233A"


def resolve_palette(registry: dict, palette_name: str, title_surface_mode: str) -> dict:
    palette = dict(registry["palettes"][palette_name])
    if title_surface_mode == "plain":
        palette["title_fg"] = resolve_plain_title_foreground(palette)
    elif registry["surface_title_fg_overrides"].get(title_surface_mode) == "auto":
        dark_primary = any(palette["primary"].startswith(prefix) for prefix in ["#1", "#2", "#3", "#4", "#5"])
        palette["title_fg"] = "#FFFFFF" if dark_primary else "#10233A"
    return palette


def compose_title_guidance(registry: dict, selection: dict) -> str:
    return " ".join([
        registry["title_systems"][selection["title_system"]],
        registry["title_decoration_modes"][selection["title_decoration_mode"]],
        registry["restrained_geometry_motifs"].get(selection.get("restrained_geometry_motif", ""), ""),
        registry["geometry_placement_guidance"].get(selection.get("restrained_geometry_placement", ""), ""),
        registry["subtitle_modes"][selection["subtitle_mode"]],
        registry["title_scale_modes"][selection["title_scale_mode"]],
        registry["title_alignment_modes"][selection["title_alignment_mode"]],
        registry["title_surface_modes"][selection["title_surface_mode"]],
        registry["title_container_modes"][selection.get("title_container_mode", "none")],
        registry["title_accent_modes"][selection["title_accent_mode"]],
        registry["title_case_modes"][selection["title_case_mode"]],
        "The opening/title treatment must be visibly distinct from a generic centered hero block. Keep it in normal flow and printable.",
    ])


def compose_cover_guidance(registry: dict, selection: dict) -> str:
    return " ".join([
        registry["cover_layouts"][selection["cover_layout"]],
        registry["cover_frame_modes"][selection["cover_frame_mode"]],
        "The cover composition must create a visibly different first-screen impression before the body begins.",
    ])


def compose_page_geometry_guidance(registry: dict, selection: dict) -> str:
    margin = selection.get("page_side_margin")
    if margin not in registry["page_side_margins"]:
        margin = "14mm"
    return (
        f"Use exactly {margin} for left and right body-safe spacing. "
        "Use an A4 page shell exactly 210mm wide and global border-box sizing. "
        "Keep title text, body text, tables, lists, summaries, and sections inside the safe area. "
        "A full-bleed title surface may span only the 210mm page shell. "
        "Keep screen and print content width, safe-area padding, typography, columns, and table geometry identical. "
        "Do not reselect, infer, convert, or override the selected margin."
    )


def main(style_request_json: str, selection_json: str) -> dict:
    request = json.loads(style_request_json)
    registry = request["registry"]
    selection = json.loads(selection_json)
    skeleton = selection["skeleton"]
    profile = registry["skeleton_profiles"][skeleton]
    palette = resolve_palette(registry, selection["palette_name"], selection["title_surface_mode"])
    page_side_margin = selection.get("page_side_margin")
    if page_side_margin not in registry["page_side_margins"]:
        page_side_margin = "14mm"
    selection["page_side_margin"] = page_side_margin

    style = {
        "skeleton": skeleton,
        "skeleton_guidance": profile["guidance"],
        "title_system": selection["title_system"],
        "title_guidance": compose_title_guidance(registry, selection),
        "title_decoration_mode": selection["title_decoration_mode"],
        "title_decoration_guidance": registry["title_decoration_modes"][selection["title_decoration_mode"]],
        "restrained_geometry_motif": selection.get("restrained_geometry_motif", ""),
        "restrained_geometry_guidance": registry["restrained_geometry_motifs"].get(selection.get("restrained_geometry_motif", ""), ""),
        "restrained_geometry_placement": selection.get("restrained_geometry_placement", ""),
        "restrained_geometry_placement_guidance": registry["geometry_placement_guidance"].get(selection.get("restrained_geometry_placement", ""), ""),
        "subtitle_mode": selection["subtitle_mode"],
        "subtitle_guidance": registry["subtitle_modes"][selection["subtitle_mode"]],
        "title_scale_mode": selection["title_scale_mode"],
        "title_scale_guidance": registry["title_scale_modes"][selection["title_scale_mode"]],
        "title_alignment_mode": selection["title_alignment_mode"],
        "title_alignment_guidance": registry["title_alignment_modes"][selection["title_alignment_mode"]],
        "title_surface_mode": selection["title_surface_mode"],
        "title_surface_guidance": registry["title_surface_modes"][selection["title_surface_mode"]],
        "title_container_mode": selection.get("title_container_mode", "none"),
        "title_container_guidance": registry["title_container_modes"][selection.get("title_container_mode", "none")],
        "title_accent_mode": selection["title_accent_mode"],
        "title_accent_guidance": registry["title_accent_modes"][selection["title_accent_mode"]],
        "title_case_mode": selection["title_case_mode"],
        "title_case_guidance": registry["title_case_modes"][selection["title_case_mode"]],
        "section_opening": selection["section_opening"],
        "section_guidance": registry["section_openings"][selection["section_opening"]],
        "section_shell": selection["section_shell"],
        "section_shell_guidance": registry["section_shells"][selection["section_shell"]],
        "cover_layout": selection["cover_layout"],
        "cover_guidance": compose_cover_guidance(registry, selection),
        "cover_frame_mode": selection["cover_frame_mode"],
        "cover_frame_guidance": registry["cover_frame_modes"][selection["cover_frame_mode"]],
        "summary_treatment": selection["summary_treatment"],
        "summary_guidance": registry["summary_treatments"][selection["summary_treatment"]],
        "divider_system": selection["divider_system"],
        "divider_guidance": registry["divider_systems"][selection["divider_system"]],
        "list_treatment": selection["list_treatment"],
        "list_guidance": registry["list_treatments"][selection["list_treatment"]],
        "table_style": selection["table_style"],
        "table_guidance": registry["table_styles"][selection["table_style"]],
        "spacing_rhythm": selection["spacing_rhythm"],
        "rhythm_guidance": registry["spacing_rhythms"][selection["spacing_rhythm"]],
        "page_side_margin": page_side_margin,
        "page_geometry_guidance": compose_page_geometry_guidance(registry, selection),
        "typography_mode": selection["typography_mode"],
        "typography_guidance": registry["typography_modes"][selection["typography_mode"]],
        "palette_name": selection["palette_name"],
        "body_column_mode": selection["body_column_mode"],
        "primary": palette["primary"],
        "secondary": palette["secondary"],
        "accent": palette["accent"],
        "neutral_bg": palette["neutral_bg"],
        "title_fg": palette["title_fg"],
        "toc_policy": profile["toc_policy"],
    }
    style["style_id"] = "|".join(style[field] for field in request["style_id_fields"])
    style["total_combinations"] = str(calculate_total_combinations(registry))

    return {
        "skeleton": style["skeleton"],
        "style_id": style["style_id"],
        "table_style": style["table_style"],
        "body_column_mode": style["body_column_mode"],
        "style_json": json.dumps(style, ensure_ascii=False),
    }
