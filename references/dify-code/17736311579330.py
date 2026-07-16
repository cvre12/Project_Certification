
import json

PUBLIC_OUTPUT_FIELDS = [
    "skeleton", "skeleton_guidance", "title_system", "title_guidance", "title_decoration_mode",
    "title_decoration_guidance", "restrained_geometry_motif", "restrained_geometry_guidance", "restrained_geometry_placement", "restrained_geometry_placement_guidance", "subtitle_mode", "subtitle_guidance", "title_scale_mode",
    "title_scale_guidance", "title_alignment_mode", "title_alignment_guidance", "title_surface_mode",
    "title_surface_guidance", "title_accent_mode", "title_accent_guidance", "title_case_mode",
    "title_case_guidance", "section_opening", "section_guidance", "section_shell",
    "section_shell_guidance", "cover_layout", "cover_guidance", "cover_frame_mode",
    "cover_frame_guidance", "summary_treatment", "summary_guidance", "divider_system",
    "divider_guidance", "list_treatment", "list_guidance", "table_style", "table_guidance",
    "spacing_rhythm", "rhythm_guidance", "page_side_margin", "page_geometry_guidance", "typography_mode", "typography_guidance",
    "palette_name", "body_column_mode", "primary", "secondary", "accent", "neutral_bg", "title_fg", "toc_policy",
]


def main(style_json: str) -> dict:
    style = json.loads(style_json)
    result = {field: style.get(field, "") for field in PUBLIC_OUTPUT_FIELDS}
    result["style_id"] = style.get("style_id", "")
    result["style_json"] = json.dumps(style, ensure_ascii=False)
    result["total_combinations"] = str(style.get("total_combinations", ""))
    return result
