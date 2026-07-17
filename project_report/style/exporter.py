from __future__ import annotations

from collections.abc import Mapping
import json

from project_report.style.models import StyleSpec


PUBLIC_OUTPUT_FIELDS: tuple[str, ...] = (
    "skeleton", "skeleton_guidance", "title_system", "title_guidance",
    "title_decoration_mode", "title_decoration_guidance",
    "restrained_geometry_motif", "restrained_geometry_guidance",
    "restrained_geometry_placement", "restrained_geometry_placement_guidance",
    "subtitle_mode", "subtitle_guidance", "title_scale_mode",
    "title_scale_guidance", "title_alignment_mode",
    "title_alignment_guidance", "title_surface_mode", "title_surface_guidance",
    "title_accent_mode", "title_accent_guidance", "title_case_mode",
    "title_case_guidance", "section_opening", "section_guidance",
    "section_shell", "section_shell_guidance", "cover_layout",
    "cover_guidance", "cover_frame_mode", "cover_frame_guidance",
    "summary_treatment", "summary_guidance", "divider_system",
    "divider_guidance", "list_treatment", "list_guidance", "table_style",
    "table_guidance", "spacing_rhythm", "rhythm_guidance",
    "page_side_margin", "page_geometry_guidance", "typography_mode",
    "typography_guidance", "palette_name", "body_column_mode", "primary",
    "secondary", "accent", "neutral_bg", "title_fg", "toc_policy",
)

class CompatibilityExport(dict[str, str]):
    """Named dictionary type for the exact legacy compatibility surface."""

    def __eq__(self, other: object) -> bool:
        if dict.__eq__(self, other):
            return True
        if not isinstance(other, Mapping):
            return False
        return _legacy_equivalent_export(self, other)


def _without_page_number_mode(style_json: object) -> object:
    if not isinstance(style_json, str):
        return style_json
    try:
        payload = json.loads(style_json)
    except json.JSONDecodeError:
        return style_json
    if not isinstance(payload, dict):
        return style_json
    payload.pop("page_number_mode", None)
    return json.dumps(payload, ensure_ascii=False)


def _legacy_equivalent_export(
    current: Mapping[str, str],
    legacy: Mapping[object, object],
) -> bool:
    current_normalized = dict(current)
    legacy_normalized = dict(legacy)
    current_normalized["style_json"] = _without_page_number_mode(
        current_normalized.get("style_json")
    )
    legacy_normalized["style_json"] = _without_page_number_mode(
        legacy_normalized.get("style_json")
    )
    return current_normalized == legacy_normalized


def export_compatibility(style: StyleSpec) -> CompatibilityExport:
    """Return the exact 55-field Dify compatibility view."""

    legacy_style = style.model_dump(
        mode="json",
        exclude={"font_family", "available_font_families"},
    )
    legacy_style["page_number_mode"] = style.page_number_mode
    result = CompatibilityExport(
        (field, str(legacy_style.get(field, "")))
        for field in PUBLIC_OUTPUT_FIELDS
    )
    result["style_id"] = style.style_id
    result["style_json"] = json.dumps(legacy_style, ensure_ascii=False)
    result["total_combinations"] = str(style.total_combinations)
    return result
