import json
import random
from math import prod


title_systems = {
    "centered_masthead": "Use a centered masthead or scholarly title block.",
    "top_banner": "Use a full-width top banner with strong contrast.",
    "top_bleed_spacing_title": "Use a top bleed accent band or block as a separate visual element above the title. The bleed element and the title text must keep a clear vertical gap between them. The bleed element must not wrap, contain, touch, or behave as a title box, card, panel, border, or container. Keep the title directly on the white page area below the bleed accent.",
    "top_short_bleed_title": "Use a short top bleed accent segment above the title. The segment must not span the full width and must keep a clear vertical gap from the title. It is a standalone visual marker, not a title container, label, pill, chip, badge, card, panel, or border.",
    "top_offset_bleed_title": "Use an offset top bleed block as a separate visual accent above the title. The block may align left or right, but it must not contain text and must not touch or wrap the title. Keep a visible vertical gap between the bleed block and the title. No shadow, no rounded card, no border, and no text inside the bleed block.",
    "side_short_bleed_title": "Use a short partial side bleed accent along the left edge near the title region. The accent is short and partial, not a full-height left band. It must remain separate from the title text and must not become a title box, title card, side label, inner frame, or title container.",
    "top_dual_bleed_title": "Use two separate top bleed bands above the title with clear spacing between the bands and the title. The bands are structural accents only. Do not place title text, metadata, labels, or summary text inside the bands. The rest of the opening must remain white and document-like, not a full hero banner.",
    "corner_bleed_title": "Use a small corner bleed block touching one page edge. The title must remain separate on the white page area and must not be placed inside the corner block. Do not use the corner bleed as a logo placeholder, badge, chip, label, card, or panel.",
    "below_title_bleed_rule": "Use a bleed rule below the title as a separate horizontal accent. The title must remain on a white background and must not be wrapped by the rule or placed inside a panel. No title card, no inner panel, and no framed title container.",
    "index_spine_bleed_title": "Use a left index-like bleed spine as a page-edge navigation accent. The main title must sit in the white content area and must not be placed inside the spine. Do not create an actual navigation menu, multi-item sidebar, title box, title card, or inner frame unless the document content explicitly requires it.",
    "four_corner_anchor_title": "Use four subtle separated corner anchors around the opening area. The anchors must remain disconnected and must not form a complete frame, card, panel, boxed title container, or border. The title stays on a white background and the corner anchors contain no text.",
    "broken_corner_frame_title": "Use short broken corner rules near the title area. The corner rules must stay separated and must not connect into a full rectangle or become a title card, title panel, inner frame, or boxed container. Keep the title directly on the white page area.",
    "diagonal_corner_marks_title": "Use two restrained diagonal corner marks, such as top-left and bottom-right or top-right and bottom-left. The marks are page composition accents only. They must not enclose the title, connect into a frame, contain text, or become badges, cards, panels, or containers.",
    "top_left_triangle_cut_title": "Use one small top-left triangular bleed or cut-corner accent as a page-edge marker. The triangle must not contain title text and must not be used as a title background, card, panel, badge, or container. Keep a clear gap between the triangle and the title.",
    "top_right_triangle_pointer_title": "Use one small top-right triangular pointer accent as a restrained visual guide. The triangle must not contain text, point aggressively into body content, cover the title, or become a title background, card, panel, badge, or container.",
    "geometric_hairline_title": "Use restrained geometric hairlines near the title, such as short horizontal, vertical, or right-angle line segments. The lines must not enclose the title, form a card, become a grid background, cross through text, or create a full frame.",
    "angled_rule_title": "Use one restrained angled or L-shaped rule near the title as a visual guide. The rule must not wrap around the title, become a flowchart, cross through text, connect into a frame, or create a title card or panel.",
    "offset_rectangle_marker_title": "Use one small offset rectangle marker near the title as a standalone visual accent. The rectangle must not sit behind the title, contain text, become a title background, card, panel, label, badge, or container. Keep the title on white.",
    "cover_block": "Use a cover-like opening block with substantial top spacing.",
    "left_bleed_title": "Use a left-side full-bleed title treatment where the bleed band itself carries the visual emphasis. Do not place the title inside any nested box, card, bordered panel, inner frame, inset rectangle, or secondary container. Only the left bleed band may use color; all remaining page areas must stay white and clean.",
    "split_header": "Use a split header with title and document meta arranged asymmetrically.",
    "hero_title": "Use an oversized hero title treatment with strong entry contrast.",
    "framed_title": "Use a framed or bordered title block with refined structure.",
    "stacked_label_title": "Use a stacked title with a small label or eyebrow above the main title.",
    "offset_kicker_title": "Use an offset kicker-title composition with asymmetrical alignment and visible hierarchy.",
    "ribbon_title": "Use a ribbon-like title treatment with a strong horizontal anchor.",
    "mono_corner_title": "Use a restrained corner-anchored title composition with technical or archival character.",
    "dual_band_title": "Use a two-band title treatment where the title and subtitle/meta sit in separated horizontal layers.",
    "editorial_kicker_title": "Use an editorial kicker plus display-title pairing with narrative energy."
}

title_style_alias_map = {
    "": "",
    "随机标题样式": "",
    "随机": "",
    "居中刊物式标题": "centered_masthead",
    "顶部横幅标题": "top_banner",
    "顶部出血间距标题": "top_bleed_spacing_title",
    "顶部短出血标题": "top_short_bleed_title",
    "顶部偏移出血标题": "top_offset_bleed_title",
    "侧边短出血标题": "side_short_bleed_title",
    "顶部双层出血标题": "top_dual_bleed_title",
    "角标出血标题": "corner_bleed_title",
    "标题下方出血线": "below_title_bleed_rule",
    "目录侧栏出血标题": "index_spine_bleed_title",
    "四角定位标题": "four_corner_anchor_title",
    "断角边框标题": "broken_corner_frame_title",
    "对角角标标题": "diagonal_corner_marks_title",
    "左上三角切角标题": "top_left_triangle_cut_title",
    "右上三角引导标题": "top_right_triangle_pointer_title",
    "几何细线标题": "geometric_hairline_title",
    "折线引导标题": "angled_rule_title",
    "偏移矩形标记标题": "offset_rectangle_marker_title",
    "封面块标题": "cover_block",
    "左侧出血标题": "left_bleed_title",
    "左右分栏标题": "split_header",
    "大号主视觉标题": "hero_title",
    "边框标题块": "framed_title",
    "标签叠层标题": "stacked_label_title",
    "错位引导标题": "offset_kicker_title",
    "横条锚定标题": "ribbon_title",
    "角落技术档案标题": "mono_corner_title",
    "双横带标题": "dual_band_title",
    "编辑专题标题": "editorial_kicker_title",
    "centered_masthead": "centered_masthead",
    "top_banner": "top_banner",
    "top_bleed_spacing_title": "top_bleed_spacing_title",
    "top_short_bleed_title": "top_short_bleed_title",
    "top_offset_bleed_title": "top_offset_bleed_title",
    "side_short_bleed_title": "side_short_bleed_title",
    "top_dual_bleed_title": "top_dual_bleed_title",
    "corner_bleed_title": "corner_bleed_title",
    "below_title_bleed_rule": "below_title_bleed_rule",
    "index_spine_bleed_title": "index_spine_bleed_title",
    "four_corner_anchor_title": "four_corner_anchor_title",
    "broken_corner_frame_title": "broken_corner_frame_title",
    "diagonal_corner_marks_title": "diagonal_corner_marks_title",
    "top_left_triangle_cut_title": "top_left_triangle_cut_title",
    "top_right_triangle_pointer_title": "top_right_triangle_pointer_title",
    "geometric_hairline_title": "geometric_hairline_title",
    "angled_rule_title": "angled_rule_title",
    "offset_rectangle_marker_title": "offset_rectangle_marker_title",
    "cover_block": "cover_block",
    "left_bleed_title": "left_bleed_title",
    "split_header": "split_header",
    "hero_title": "hero_title",
    "framed_title": "framed_title",
    "stacked_label_title": "stacked_label_title",
    "offset_kicker_title": "offset_kicker_title",
    "ribbon_title": "ribbon_title",
    "mono_corner_title": "mono_corner_title",
    "dual_band_title": "dual_band_title",
    "editorial_kicker_title": "editorial_kicker_title",
}

section_openings = {
    "thin_rules": "Open sections with thin horizontal rules and disciplined spacing.",
    "large_chapter_breaks": "Open sections with large chapter-like breaks and generous whitespace.",
    "left_bars": "Open sections with strong left accent bars or vertical rules.",
    "label_tabs": "Open sections with report-style labels or tabs.",
    "alternating_bands": "Use alternating soft section bands or background shifts.",
    "numbered_blocks": "Use numbered section openers with structured visual hierarchy."
}

section_shells = {
    "pure_flow": "Keep the main body as pure continuous flow with minimal containers.",
    "soft_panels": "Wrap a limited number of key sections in soft panels while leaving most body flow continuous.",
    "mixed_flow_summary": "Use a mostly continuous body with one or two summary-oriented inserts.",
    "framed_sections": "Use restrained framed section wrappers with quiet borders and internal spacing.",
    "inset_blocks": "Use inset content blocks for selected sections to create measured structure.",
    "chapter_sheets": "Treat key sections like chapter sheets with clear outer spacing and section separation."
}

cover_layouts = {
    "journal_cover": "Opening resembles a scholarly publication header with concise meta framing.",
    "banded_cover": "Opening uses a strong horizontal band or cover stripe.",
    "centered_cover": "Opening uses a centered cover composition with controlled whitespace.",
    "split_cover": "Opening splits title and supporting meta areas asymmetrically.",
    "editorial_cover": "Opening behaves like a long-form editorial cover with strong hero treatment.",
    "framed_cover": "Opening is framed or bordered like a premium proposal cover.",
    "left_spine_cover": "Opening uses a left-spine visual anchor or vertical band while keeping content in normal flow.",
    "top_ribbon_cover": "Opening uses a narrow ribbon or cap band above the main title block.",
    "inset_panel_cover": "Opening places title content inside a centered inset panel with outer breathing room.",
    "asym_cover": "Opening uses an asymmetric cover composition with visibly uneven title and supporting blocks.",
    "narrow_column_cover": "Opening uses a narrow-column title stack for a more editorial or memo-like start.",
    "layered_band_cover": "Opening uses layered horizontal bands with title emphasis concentrated in one band."
}

summary_treatments = {
    "none": "Do not create a dedicated summary card or executive summary panel.",
    "summary_strip": "Use a narrow summary strip or kicker directly under the opening title area.",
    "executive_box": "Use one restrained executive-summary box near the beginning.",
    "quote_pullout": "Use one editorial-style pullout or highlighted excerpt treatment for a key summary.",
    "metric_band": "Use one horizontal metric or key-points band for bounded summary content.",
    "side_note": "Use a compact side-note or inset summary treatment without dashboard styling."
}

divider_systems = {
    "hairline": "Use fine hairline dividers and quiet separation.",
    "bold_bars": "Use stronger bars or thicker separators for decisive structure.",
    "accent_ticks": "Use small accent ticks or markers near headings rather than heavy lines.",
    "label_rules": "Use rule-plus-label combinations for section separation.",
    "band_breaks": "Use background band changes as the main divider logic.",
    "corner_marks": "Use restrained corner-like framing marks around some headings or section starts."
}

list_treatments = {
    "classic_bullets": "Lists use classic bullets with restrained indentation.",
    "square_bullets": "Lists use square bullets or disciplined markers.",
    "numbered_steps": "Lists use ordered step markers where suitable.",
    "dash_lists": "Lists use understated dash-led list styling.",
    "accent_markers": "Lists use subtle accent-colored markers."
}

table_styles = {
    "academic_minimal": "Tables should be minimal, publication-like, and low-decoration.",
    "consulting_grid": "Tables should be crisp, executive-ready, and clearly gridded.",
    "docs_table": "Tables should feel like modern product documentation tables.",
    "elegant_thin_line": "Tables should be refined, thin-lined, and understated.",
    "engineering_sheet": "Tables should resemble engineering sheets or technical matrices."
}

spacing_rhythms = {
    "dense": "Use a tighter, information-dense spacing rhythm.",
    "balanced": "Use a balanced professional spacing rhythm.",
    "airy": "Use larger spacing and clearer section breathing room.",
    "luxurious": "Use very generous whitespace and slower visual pacing."
}

page_side_margins = {
    "12mm": "Use exactly 12mm left and right body-safe spacing.",
    "13mm": "Use exactly 13mm left and right body-safe spacing.",
    "14mm": "Use exactly 14mm left and right body-safe spacing.",
    "15mm": "Use exactly 15mm left and right body-safe spacing.",
    "16mm": "Use exactly 16mm left and right body-safe spacing.",
    "17mm": "Use exactly 17mm left and right body-safe spacing.",
    "18mm": "Use exactly 18mm left and right body-safe spacing.",
}

page_side_margin_compat = {
    "dense": ["12mm", "13mm"],
    "balanced": ["13mm", "14mm", "15mm"],
    "airy": ["15mm", "16mm", "17mm"],
    "luxurious": ["17mm", "18mm"],
}

typography_modes = {
    "serif_formal": "Use a formal serif-led typographic hierarchy.",
    "sans_clean": "Use a clean modern sans-serif hierarchy.",
    "editorial_mix": "Use a controlled editorial mix of serif and sans-serif.",
    "docs_ui": "Use a product-documentation sans-serif hierarchy with compact UI-like precision.",
    "proposal_luxury": "Use a refined proposal-oriented typographic hierarchy with elegant contrast."
}

title_decoration_modes = {
    "none": "Keep the title block visually clean with no extra ornament beyond spacing and typography.",
    "overline_label": "Add a small overline label or eyebrow above the title.",
    "underline_rule": "Add a restrained underline or baseline rule under the title block.",
    "left_rule": "Use a visible left-side rule aligned with the title stack.",
    "corner_brackets": "Use subtle corner brackets or corner marks around the title region.",
    "boxed_eyebrow": "Place a compact boxed eyebrow label above the title.",
    "micro_kicker": "Use a tiny kicker line above the title for added hierarchy.",
    "accent_chip": "Use a small accent chip or pill-like marker near the title block.",
    "restrained_geometry": "Use exactly one restrained geometric motif for the primary document title from the selected approved motif guidance. Preserve generous whitespace. Use only 1 to 3 small primitives. Never overlap text, form a heavy complete frame, create a dense grid, use a large shape, or produce aggressive poster-like decoration. Never omit the selected motif. If the primary document title wraps to three or more lines, reduce the motif size, stroke weight, occupied area, or visual intensity while preserving the selected motif's recognizable identity. A long or multi-line title is not permission to remove or replace the selected motif."
}

restrained_geometry_motif_labels = {
    "hairline": "single short horizontal line",
    "double-line": "two short horizontal lines",
    "asym-line": "asymmetric horizontal double line",
    "vertical": "single short vertical line",
    "dual-vertical": "two short vertical lines",
    "underline": "restrained title underline",
    "overline": "restrained eyebrow overline",
    "l-tl": "top-left L-corner",
    "l-tr": "top-right L-corner",
    "l-bl": "bottom-left L-corner",
    "l-br": "bottom-right L-corner",
    "l-diag-a": "top-left and bottom-right disconnected L-corners",
    "l-diag-b": "top-right and bottom-left disconnected L-corners",
    "four-corners": "four disconnected L-corners",
    "crop-marks": "four micro crop corners",
    "stepped-l": "stepped L-corner",
    "double-l": "nested double L-corner",
    "long-l-h": "horizontal long L-corner",
    "long-l-v": "vertical long L-corner",
    "top-pair-l": "top left-and-right L pair",
    "bottom-pair-l": "bottom left-and-right L pair",
    "left-pair-l": "left top-and-bottom L pair",
    "offset-pair-l": "offset double L-corner",
    "single-dot": "single small solid dot",
    "dot-row": "short three-dot sequence",
    "solid-bar": "small solid rectangular bar",
    "outline-rect": "small outlined rectangle",
    "offset-rects": "two small offset outlined rectangles",
    "triangle-cut": "small page-corner triangle",
    "triangle-pointer": "small restrained pointer triangle",
    "diamond": "small diamond marker",
    "solid-square": "small solid square",
    "outline-square": "small outlined square",
    "paired-squares": "two small offset squares",
    "line-dot": "short line with one endpoint dot",
    "l-dot": "L-corner with one small dot",
    "l-line": "L-corner with one short guide line",
    "ring-line": "small outlined circle with one short line",
    "spine-ticks": "short side spine with two micro ticks",
    "top-segment": "short top-edge color segment",
    "tri-line": "small corner triangle with one short horizontal line"
}

title_decoration_weights = {
    "default": 1,
    "restrained_geometry": 3,
}

restrained_geometry_motifs = {
    key: (
        "Use the " + label + " as the only geometric motif for the primary document title. Render it exactly ""once as one coherent motif group inside the document-title block, visibly adjacent to the primary ""<h1>. Keep it small, orthogonal or minimally shaped, separated from all text, and colored with the ""palette primary or accent. Do not turn it into a title container or background, and do not substitute ""a section-heading marker or generic divider for it."
    )
    for key, label in restrained_geometry_motif_labels.items()
}

geometry_motif_placement_pools = {
    "hairline": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 2},
    "double-line": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 2},
    "asym-line": {"below_title_start": 3, "below_title_center": 1, "below_title_end": 3},
    "vertical": {"title_side_start": 1, "title_side_end": 1},
    "dual-vertical": {"title_side_start": 1, "title_side_end": 1},
    "underline": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 2},
    "overline": {"above_title_start": 3, "above_title_center": 2, "above_title_end": 2},
    "l-tl": {"title_top_start_corner": 4, "above_title_start": 1},
    "l-tr": {"title_top_end_corner": 4, "above_title_end": 1},
    "l-bl": {"title_bottom_start_corner": 4, "below_title_start": 2},
    "l-br": {"title_bottom_end_corner": 4, "below_title_end": 2},
    "l-diag-a": {"title_diagonal_start_end": 1},
    "l-diag-b": {"title_diagonal_end_start": 1},
    "four-corners": {"title_four_corners": 1},
    "crop-marks": {"title_four_outer_corners": 1},
    "stepped-l": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 2},
    "double-l": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 2},
    "long-l-h": {"below_title_start": 3, "below_title_center": 1, "below_title_end": 2},
    "long-l-v": {"title_side_start": 1, "title_side_end": 1},
    "top-pair-l": {"title_top_pair": 1},
    "bottom-pair-l": {"title_bottom_pair": 1},
    "left-pair-l": {"title_side_start_pair": 1},
    "offset-pair-l": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 2},
    "single-dot": {"above_title_start": 1, "above_title_end": 1, "below_title_start": 2, "below_title_center": 2, "below_title_end": 2},
    "dot-row": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 2},
    "solid-bar": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 2},
    "outline-rect": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 2},
    "offset-rects": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 2},
    "triangle-cut": {"title_top_start_corner": 1, "title_top_end_corner": 1},
    "triangle-pointer": {"below_title_start": 3, "below_title_center": 1, "below_title_end": 3},
    "diamond": {"above_title_center": 1, "below_title_start": 2, "below_title_center": 2, "below_title_end": 2},
    "solid-square": {"above_title_start": 1, "above_title_end": 1, "below_title_start": 2, "below_title_end": 2},
    "outline-square": {"above_title_start": 1, "above_title_end": 1, "below_title_start": 2, "below_title_center": 1, "below_title_end": 2},
    "paired-squares": {"above_title_start": 1, "above_title_end": 1, "below_title_start": 2, "below_title_end": 2},
    "line-dot": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 2},
    "l-dot": {"below_title_start": 3, "below_title_center": 1, "below_title_end": 3},
    "l-line": {"below_title_start": 3, "below_title_center": 1, "below_title_end": 3},
    "ring-line": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 2},
    "spine-ticks": {"title_side_start": 1, "title_side_end": 1},
    "top-segment": {"above_title_start": 3, "above_title_center": 2, "above_title_end": 2},
    "tri-line": {"below_title_start": 3, "below_title_center": 2, "below_title_end": 3},
}

geometry_placement_specific_guidance = {
    "above_title_start": "Render the motif in normal flow before the complete title and align it with the title's logical start edge, keeping 8 to 14px clearance above the title.",
    "above_title_center": "Render the motif in normal flow before the complete title and center it relative to the primary title width, keeping 8 to 14px clearance above the title.",
    "above_title_end": "Render the motif in normal flow before the complete title and align it with the title's logical end edge, keeping 8 to 14px clearance above the title.",
    "below_title_start": "Render the motif in normal flow after the complete title and align it with the title's logical start edge, keeping 10 to 14px clearance below the title.",
    "below_title_center": "Render the motif in normal flow after the complete title and center it relative to the primary title width, keeping 10 to 14px clearance below the title.",
    "below_title_end": "Render the motif in normal flow after the complete title and align it with the title's logical end edge, keeping 10 to 14px clearance below the title.",
    "title_side_start": "Use one small fixed-width ornament column at the logical start side of the title, keep 12 to 18px text clearance, and let the title host fill all remaining safe width.",
    "title_side_end": "Use one small fixed-width ornament column at the logical end side of the title, keep 12 to 18px text clearance, and let the title host fill all remaining safe width.",
    "title_top_start_corner": "Anchor the motif to the top logical-start corner of the full document-title block with fixed clearance from title text.",
    "title_top_end_corner": "Anchor the motif to the top logical-end corner of the full document-title block with fixed clearance from title text.",
    "title_bottom_start_corner": "Anchor the motif to the bottom logical-start corner after the complete title with fixed clearance from title text.",
    "title_bottom_end_corner": "Anchor the motif to the bottom logical-end corner after the complete title with fixed clearance from title text.",
    "title_top_pair": "Render both disconnected top corner primitives as one motif group at the title block's logical start and end corners.",
    "title_bottom_pair": "Render both disconnected bottom corner primitives as one motif group after the complete title at the logical start and end corners.",
    "title_side_start_pair": "Render both disconnected start-side corner primitives as one motif group at the top and bottom of the full title block.",
    "title_diagonal_start_end": "Render one disconnected primitive at the top logical-start corner and one at the bottom logical-end corner as one motif group.",
    "title_diagonal_end_start": "Render one disconnected primitive at the top logical-end corner and one at the bottom logical-start corner as one motif group.",
    "title_four_corners": "Render four small disconnected corner primitives at the four corners of the full title block without joining them into a frame.",
    "title_four_outer_corners": "Render four micro crop-style primitives just inside the four outer corners of the full title block without forming a border.",
}

geometry_placement_base_guidance = (
    "The placement belongs only to the primary <h1> inside its document-title block. "
    "Render exactly one coherent data-document-title-decoration group, set its data-decoration-placement attribute to the selected token, "
    "never move or copy it into h2/h3 section headings, and keep the title host inside the page safe area."
)

geometry_placement_guidance = {
    key: value + " " + geometry_placement_base_guidance
    for key, value in geometry_placement_specific_guidance.items()
}

geometry_motif_families = {
    **{key: "line" for key in ["hairline", "double-line", "asym-line", "vertical", "dual-vertical", "underline", "overline"]},
    **{key: "corner" for key in ["l-tl", "l-tr", "l-bl", "l-br", "l-diag-a", "l-diag-b", "four-corners", "crop-marks", "stepped-l", "double-l", "long-l-h", "long-l-v", "top-pair-l", "bottom-pair-l", "left-pair-l", "offset-pair-l"]},
    **{key: "shape" for key in ["single-dot", "dot-row", "solid-bar", "outline-rect", "offset-rects", "triangle-cut", "triangle-pointer", "diamond", "solid-square", "outline-square", "paired-squares"]},
    **{key: "combo" for key in ["line-dot", "l-dot", "l-line", "ring-line", "spine-ticks", "top-segment", "tri-line"]},
}

title_system_blocked_geometry_families = {
    "left_bleed_title": ["combo"],
    "top_bleed_spacing_title": ["combo"],
    "top_short_bleed_title": ["combo"],
    "top_offset_bleed_title": ["combo"],
    "side_short_bleed_title": ["combo"],
    "top_dual_bleed_title": ["combo"],
    "corner_bleed_title": ["corner", "combo"],
    "below_title_bleed_rule": ["line", "combo"],
    "index_spine_bleed_title": ["combo"],
    "four_corner_anchor_title": ["corner"],
    "broken_corner_frame_title": ["corner"],
    "diagonal_corner_marks_title": ["corner"],
    "top_left_triangle_cut_title": ["shape", "combo"],
    "top_right_triangle_pointer_title": ["shape", "combo"],
    "geometric_hairline_title": ["line"],
    "angled_rule_title": ["line"],
    "offset_rectangle_marker_title": ["shape"]
}

subtitle_modes = {
    "none": "Do not force a subtitle if the source does not naturally support one.",
    "short_descriptor": "Use a short descriptor subtitle below the title when appropriate.",
    "two_part_descriptor": "Use a concise two-part descriptor subtitle or subline.",
    "thin_kicker_line": "Use a thin kicker-like subtitle line in restrained text.",
    "institutional_subtitle": "Use a formal organization or document descriptor beneath the title.",
    "concise_scope_line": "Use a narrow scope line summarizing the document focus in one compact line.",
    "industry_scope_line": "Use a subtitle that frames the industry, domain, or application scope in a concise professional line.",
    "region_context_line": "Use a subtitle that lightly anchors the document in a market, region, or deployment context.",
    "issue_focus_line": "Use a subtitle that points to the core issue, challenge, or problem being addressed.",
    "value_statement": "Use a concise value-oriented subtitle emphasizing the practical significance or expected impact.",
    "methodology_line": "Use a subtitle that hints at the method, framework, or technical route without becoming verbose.",
    "time_horizon_line": "Use a subtitle that suggests a planning horizon, stage, or reporting window in a restrained way.",
    "audience_line": "Use a subtitle that implies the intended audience such as decision-makers, engineers, or reviewers.",
    "document_type_line": "Use a subtitle that clearly reinforces the document type, such as proposal, plan, report, or assessment.",
    "status_line": "Use a subtitle that signals the document status, such as draft, internal review, final submission, or working version.",
    "compliance_line": "Use a subtitle that lightly conveys a standards, governance, or compliance-oriented framing.",
    "contrast_subline": "Use a subtitle built around a contrast or tension, such as challenge versus response or current state versus target state.",
    "numeric_signal_line": "Use a subtitle that includes a compact quantitative signal, such as scale, target, or metric-oriented cue, when natural.",
    "outcome_hint_line": "Use a subtitle that subtly hints at the key outcome, deliverable, or transformation goal.",
    "minimalist_meta_line": "Use a very restrained metadata-like subtitle with sparse wording and strong editorial control.",
    "dual_phrase_line": "Use a subtitle composed of two short balanced phrases separated cleanly for rhythm and clarity.",
    "question_subline": "Use a subtitle phrased as a compact guiding question when the document benefits from an inquiry-driven tone.",
    "action_subline": "Use a subtitle framed around an action or directive, suggesting movement, execution, or implementation.",
    "scenario_subline": "Use a subtitle that frames the document through a scenario, use-case, or operating context.",
    "strategic_subline": "Use a subtitle with a strategic tone that connects direction, positioning, or roadmap intent.",
    "technical_depth_line": "Use a subtitle that signals technical depth, system complexity, or engineering rigor in a concise form.",
    "business_bridge_line": "Use a subtitle that bridges technical content with business relevance or deployment value.",
    "risk_focus_line": "Use a subtitle that foregrounds uncertainty, control points, or risk-management emphasis.",
    "capability_line": "Use a subtitle that highlights capability-building, platform competence, or organizational readiness.",
    "programmatic_line": "Use a subtitle that feels like part of a broader program, initiative, or portfolio structure.",
    "evidence_line": "Use a subtitle that suggests evidence, validation, benchmarking, or analytical grounding.",
    "design_intent_line": "Use a subtitle that conveys design intent, system philosophy, or solution posture in compact wording."
}

title_scale_modes = {
    "restrained": "Keep the title modest and controlled rather than oversized.",
    "standard": "Use a standard professional title size with clear hierarchy.",
    "assertive": "Use a noticeably assertive title size.",
    "oversized": "Use an intentionally oversized title treatment, but keep it printable and wrap-safe.",
    "compressed_large": "Use a large title that wraps tightly in a disciplined stack."
}

title_alignment_modes = {
    "centered": "Center the title block.",
    "left": "Left-align the title block.",
    "split": "Arrange title and supporting elements in a split composition.",
    "offset_left": "Use a left-offset composition with visible asymmetry.",
    "narrow_column": "Create a narrow-column impression through alignment, typography, and supporting elements, while the document-title block still fills the full available safe width and the primary <h1> may use that width. Never apply a max-width percentage, fit-content, max-content, or inline-size cap to the document-title block or primary <h1>."
}

title_surface_modes = {
    "plain": "Keep the title-bearing area white or transparent on the white page. Remove colored fills from title cards, panels, bands, high-contrast blocks, inset containers, and any other large surface carrying title text. Preserve the selected title system, typography, alignment, spacing, title foreground color, accent words, labels, rules, borders, L-corners, geometric marks, and other independent decorations. Decorative color must remain separate from the title-bearing background.",
    "soft_tint": "Place the title on a softly tinted background area.",
    "solid_band": "Place the title inside a solid-color band or strip.",
    "framed_panel": "Place the title inside a framed panel.",
    "tinted_card": "Place the title inside a softly tinted card-like panel.",
    "high_contrast_block": "Use a high-contrast title block with strong separation from the page background."
}

title_container_modes = {
    "none": "Do not create any nested title card, title shell, title panel, inner frame, inset rectangle, or secondary title container. The title content sits directly in the selected cover area.",
    "embedded_card": "Use one deliberate nested title card or shell inside the opening area. This is the only mode where an inner title card, panel, or bordered title container is allowed.",
    "inset_panel": "Use one restrained inset title panel with clear padding and subtle separation. Do not combine it with additional inner cards.",
    "summary_attached": "Allow one compact summary strip attached to the title area, but do not wrap it inside another card or frame."
}

cover_frame_modes = {
    "none": "Do not add any outer frame, inner frame, border, boxed cover, card, panel, inset rectangle, or secondary container to the cover/title region.",
    "thin_outline": "Use a thin outer outline around the cover/title region.",
    "double_rule": "Use a refined double-rule frame treatment.",
    "side_spine": "Use a side spine or side band framing treatment.",
    "top_band": "Use a top band framing treatment above the title region.",
    "inset_panel": "Use an inset panel frame treatment with inner padding."
}

title_accent_modes = {
    "none": "Do not emphasize a specific accent zone within the title block.",
    "accent_word": "Allow one part of the title hierarchy to receive accent emphasis if natural.",
    "kicker_accent": "Put the accent emphasis mainly in the kicker or eyebrow element.",
    "divider_accent": "Put the accent emphasis in the divider or rule near the title.",
    "subtitle_accent": "Put the accent emphasis in the subtitle or descriptor line.",
    "border_accent": "Put the accent emphasis on the border or frame of the title block."
}

title_case_modes = {
    "title_case": "Use title case or normal headline casing.",
    "sentence_case": "Use sentence-style casing rather than a formal masthead casing.",
    "uppercase_short_only": "Uppercase only short kicker or label elements, not the full long title.",
    "small_caps_feel": "Imply a small-caps editorial feeling for short labels or supporting text where safe."
}

palettes = {
"navy_ice": {"primary":"#1F3A5F","secondary":"#EAF0F6","accent":"#6C8FB3","neutral_bg":"#FFFFFF","title_fg":"#FFFFFF"},
"forest_mist": {"primary":"#1F5C4B","secondary":"#EDF6F2","accent":"#7AAE9B","neutral_bg":"#FEFFFE","title_fg":"#FFFFFF"},
"burgundy_gold": {"primary":"#5B2333","secondary":"#F7F1F3","accent":"#C89B3C","neutral_bg":"#FCFAF8","title_fg":"#FFFFFF"},
"graphite_blue": {"primary":"#243447","secondary":"#EEF2F6","accent":"#3B82F6","neutral_bg":"#FCFDFE","title_fg":"#FFFFFF"},
"ivory_bronze": {"primary":"#2B2B2B","secondary":"#F5F1EA","accent":"#A8743B","neutral_bg":"#FFFDF9","title_fg":"#FFFFFF"},
"slate_orange": {"primary":"#334155","secondary":"#F1F5F9","accent":"#EA8A1A","neutral_bg":"#FFFFFF","title_fg":"#FFFFFF"},
"teal_gray": {"primary":"#12343B","secondary":"#E7F3F3","accent":"#1EA7A1","neutral_bg":"#F7FBFB","title_fg":"#FFFFFF"},
"copper_sand": {"primary":"#5A3E2B","secondary":"#F6EFEA","accent":"#C47F3C","neutral_bg":"#FFFCFA","title_fg":"#FFFFFF"},
"charcoal_cyan": {"primary":"#1F2937","secondary":"#EDF6F9","accent":"#0891B2","neutral_bg":"#FBFEFF","title_fg":"#FFFFFF"},
"sand_ink": {"primary":"#3A312C","secondary":"#F6EEE4","accent":"#8D4E2F","neutral_bg":"#FFFDF9","title_fg":"#FFFFFF"},
"emerald_cream": {"primary":"#1F6B4F","secondary":"#F2F8F3","accent":"#2FA36B","neutral_bg":"#FFFEFB","title_fg":"#FFFFFF"},
"plum_stone": {"primary":"#4B3B52","secondary":"#F3EEF6","accent":"#8C5FBF","neutral_bg":"#FCFAFE","title_fg":"#FFFFFF"},
"stone_amber": {"primary":"#3D3B38","secondary":"#F6F2EA","accent":"#D1913C","neutral_bg":"#FFFDFC","title_fg":"#FFFFFF"},
"ink_sky": {"primary":"#11243A","secondary":"#EDF4FA","accent":"#4F88C6","neutral_bg":"#FBFDFF","title_fg":"#FFFFFF"},
"clay_linen": {"primary":"#6A4A3C","secondary":"#F7EFEA","accent":"#C87D56","neutral_bg":"#FFFDFC","title_fg":"#FFFFFF"},
"sage_paper": {"primary":"#35594A","secondary":"#F0F6F2","accent":"#7CA58E","neutral_bg":"#FCFEFC","title_fg":"#FFFFFF"},
"midnight_lime": {"primary":"#1E293B","secondary":"#EEF6EF","accent":"#84CC16","neutral_bg":"#FBFFFB","title_fg":"#FFFFFF"},
"mist_charcoal": {"primary":"#2E3440","secondary":"#F3F5F8","accent":"#8892A6","neutral_bg":"#FFFFFF","title_fg":"#FFFFFF"},
"paper_navy": {"primary":"#EAF0F6","secondary":"#FFFFFF","accent":"#355C8A","neutral_bg":"#FFFFFF","title_fg":"#10233A"},
"sand_black": {"primary":"#F1E8DB","secondary":"#FFFFFF","accent":"#7B5A3B","neutral_bg":"#FFFDFC","title_fg":"#1F1A17"},

"cobalt_fog": {"primary":"#1E40AF","secondary":"#EEF4FF","accent":"#60A5FA","neutral_bg":"#FCFEFF","title_fg":"#FFFFFF"},
"indigo_silver": {"primary":"#312E81","secondary":"#F1F2FB","accent":"#94A3B8","neutral_bg":"#FBFCFF","title_fg":"#FFFFFF"},
"steel_teal": {"primary":"#264653","secondary":"#EDF5F6","accent":"#2A9D8F","neutral_bg":"#FBFEFE","title_fg":"#FFFFFF"},
"dusk_coral": {"primary":"#3D405B","secondary":"#F8F2F1","accent":"#E07A5F","neutral_bg":"#FFFDFC","title_fg":"#FFFFFF"},
"ruby_ash": {"primary":"#6B1F2A","secondary":"#F8F1F3","accent":"#C08497","neutral_bg":"#FFFDFE","title_fg":"#FFFFFF"},
"walnut_cream": {"primary":"#4E342E","secondary":"#F7F2ED","accent":"#C08A5B","neutral_bg":"#FFFCF9","title_fg":"#FFFFFF"},
"moss_charcoal": {"primary":"#2F4F3E","secondary":"#F0F5F1","accent":"#7A9E7E","neutral_bg":"#FCFEFC","title_fg":"#FFFFFF"},
"ocean_slate": {"primary":"#0F4C5C","secondary":"#ECF6F8","accent":"#5FA8D3","neutral_bg":"#FAFDFE","title_fg":"#FFFFFF"},
"alpine_blue": {"primary":"#274C77","secondary":"#EEF4FA","accent":"#6096BA","neutral_bg":"#FCFEFF","title_fg":"#FFFFFF"},
"cedar_gold": {"primary":"#5A3A22","secondary":"#F8F1E9","accent":"#D4A373","neutral_bg":"#FFFCF8","title_fg":"#FFFFFF"},
"rose_taupe": {"primary":"#6D435A","secondary":"#F7F1F4","accent":"#B07D92","neutral_bg":"#FFFDFE","title_fg":"#FFFFFF"},
"ash_olive": {"primary":"#4A4E3B","secondary":"#F4F5EE","accent":"#A3B18A","neutral_bg":"#FEFEFB","title_fg":"#FFFFFF"},
"frost_denim": {"primary":"#355070","secondary":"#EFF4F8","accent":"#6D8FB5","neutral_bg":"#FCFEFF","title_fg":"#FFFFFF"},
"orchid_smoke": {"primary":"#5C5470","secondary":"#F4F1F8","accent":"#B497BD","neutral_bg":"#FDFCFE","title_fg":"#FFFFFF"},
"obsidian_mint": {"primary":"#1B262C","secondary":"#EFF7F5","accent":"#5FC9A6","neutral_bg":"#FBFEFD","title_fg":"#FFFFFF"},
"wine_paper": {"primary":"#7B2D43","secondary":"#FAF1F4","accent":"#D17B88","neutral_bg":"#FFFDFE","title_fg":"#FFFFFF"},
"denim_sand": {"primary":"#3A506B","secondary":"#F5F2EC","accent":"#C2A878","neutral_bg":"#FFFDFC","title_fg":"#FFFFFF"},
"iron_amber": {"primary":"#374151","secondary":"#F6F2EA","accent":"#D49A3A","neutral_bg":"#FFFEFC","title_fg":"#FFFFFF"},
"pine_ice": {"primary":"#1E4D40","secondary":"#ECF7F3","accent":"#7CC6B2","neutral_bg":"#FBFEFD","title_fg":"#FFFFFF"},
"marine_linen": {"primary":"#1D3557","secondary":"#F7F2EA","accent":"#A8DADC","neutral_bg":"#FFFDF9","title_fg":"#FFFFFF"},
"violet_steel": {"primary":"#433D5B","secondary":"#F3F2F8","accent":"#8E9AAF","neutral_bg":"#FCFCFE","title_fg":"#FFFFFF"},
"terracotta_fog": {"primary":"#7F5539","secondary":"#F8F2EE","accent":"#D08C60","neutral_bg":"#FFFDFC","title_fg":"#FFFFFF"},
"eclipse_blue": {"primary":"#1B263B","secondary":"#EDF2F8","accent":"#778DA9","neutral_bg":"#FBFDFF","title_fg":"#FFFFFF"},
"jade_parchment": {"primary":"#2D6A4F","secondary":"#F3F8F3","accent":"#74C69D","neutral_bg":"#FEFFFD","title_fg":"#FFFFFF"},
"onyx_copper": {"primary":"#262626","secondary":"#F6F0EB","accent":"#B87333","neutral_bg":"#FFFCFA","title_fg":"#FFFFFF"},
"pearl_ink": {"primary":"#F5F7FA","secondary":"#FFFFFF","accent":"#5B6C8F","neutral_bg":"#FFFFFF","title_fg":"#1F2A44"},
"glacier_navy": {"primary":"#274060","secondary":"#EFF5FA","accent":"#8EB8E5","neutral_bg":"#FCFEFF","title_fg":"#FFFFFF"},
"cocoa_stone": {"primary":"#5B4636","secondary":"#F5F0EB","accent":"#A98467","neutral_bg":"#FFFDFB","title_fg":"#FFFFFF"},
"aurora_teal": {"primary":"#155E75","secondary":"#ECF8FA","accent":"#22D3EE","neutral_bg":"#FAFEFF","title_fg":"#FFFFFF"},
"ember_cream": {"primary":"#7C2D12","secondary":"#FBF3EE","accent":"#F97316","neutral_bg":"#FFFDFC","title_fg":"#FFFFFF"},
"royal_plum": {"primary":"#581C87","secondary":"#F7F1FB","accent":"#A855F7","neutral_bg":"#FEFBFF","title_fg":"#FFFFFF"},
"smoke_gold": {"primary":"#44403C","secondary":"#F8F4EC","accent":"#EAB308","neutral_bg":"#FFFDF9","title_fg":"#FFFFFF"},
"driftwood_blue": {"primary":"#536878","secondary":"#EEF4F8","accent":"#6FA3C8","neutral_bg":"#FCFEFF","title_fg":"#FFFFFF"},
"petrol_sand": {"primary":"#1F4E5F","secondary":"#F6F0E8","accent":"#C69C6D","neutral_bg":"#FFFCF8","title_fg":"#FFFFFF"},
"mulberry_mist": {"primary":"#5A2A4D","secondary":"#F8F2F7","accent":"#C084B4","neutral_bg":"#FFFDFE","title_fg":"#FFFFFF"},
"olive_linen": {"primary":"#606C38","secondary":"#F6F4EB","accent":"#BCB88A","neutral_bg":"#FFFEFA","title_fg":"#FFFFFF"},
"sapphire_paper": {"primary":"#EAF2FF","secondary":"#FFFFFF","accent":"#2563EB","neutral_bg":"#FFFFFF","title_fg":"#16325C"},
"basalt_cyan": {"primary":"#2B2D42","secondary":"#EDF8FA","accent":"#06B6D4","neutral_bg":"#FBFEFF","title_fg":"#FFFFFF"},
"dusk_lilac": {"primary":"#51425F","secondary":"#F6F2F9","accent":"#B39BC8","neutral_bg":"#FDFCFE","title_fg":"#FFFFFF"},
"chestnut_ash": {"primary":"#6B4226","secondary":"#F6F1ED","accent":"#B08968","neutral_bg":"#FFFDFC","title_fg":"#FFFFFF"},
"lagoon_gray": {"primary":"#275D6E","secondary":"#EDF6F7","accent":"#7FB3C8","neutral_bg":"#FBFEFE","title_fg":"#FFFFFF"},
"raven_rose": {"primary":"#3C2F41","secondary":"#F8F2F5","accent":"#D4A5A5","neutral_bg":"#FFFDFE","title_fg":"#FFFFFF"},
"bronze_frost": {"primary":"#5C4033","secondary":"#F3F7F9","accent":"#C68B59","neutral_bg":"#FCFEFF","title_fg":"#FFFFFF"},
"pine_smoke": {"primary":"#2D4739","secondary":"#F3F5F3","accent":"#93A89A","neutral_bg":"#FDFEFD","title_fg":"#FFFFFF"},
"citrine_ink": {"primary":"#2D2A1F","secondary":"#FAF8EF","accent":"#D4B24C","neutral_bg":"#FFFEF9","title_fg":"#FFFFFF"},
"flint_sage": {"primary":"#4B5563","secondary":"#F1F6F3","accent":"#7C9D8A","neutral_bg":"#FCFEFD","title_fg":"#FFFFFF"},
"deep_sea_foam": {"primary":"#0F3D3E","secondary":"#EDF8F6","accent":"#5ED3C6","neutral_bg":"#FAFEFD","title_fg":"#FFFFFF"},
"lunar_charcoal": {"primary":"#2A2D34","secondary":"#F4F5F7","accent":"#9CA3AF","neutral_bg":"#FFFFFF","title_fg":"#FFFFFF"},
"ash_blue": {"primary":"#EAF1F7","secondary":"#FFFFFF","accent":"#5B7C99","neutral_bg":"#FFFFFF","title_fg":"#22384D"},
"linen_maroon": {"primary":"#6E2237","secondary":"#F9F2F4","accent":"#C07A8C","neutral_bg":"#FFFDFE","title_fg":"#FFFFFF"},
"storm_olive": {"primary":"#3F4F3A","secondary":"#F3F5F0","accent":"#9FB37A","neutral_bg":"#FDFEFC","title_fg":"#FFFFFF"},
"arctic_steel": {"primary":"#3F5C73","secondary":"#F1F7FB","accent":"#9BC1D9","neutral_bg":"#FCFEFF","title_fg":"#FFFFFF"},
"ceramic_teal": {"primary":"#E9F7F7","secondary":"#FFFFFF","accent":"#2A9D8F","neutral_bg":"#FFFFFF","title_fg":"#184E4A"},
"noir_champagne": {"primary":"#1C1C1C","secondary":"#F9F3E8","accent":"#D4AF75","neutral_bg":"#FFFDF9","title_fg":"#FFFFFF"},

"crimson_frost": {"primary":"#7F1D1D","secondary":"#FCF2F2","accent":"#F87171","neutral_bg":"#FFFDFD","title_fg":"#FFFFFF"},
"azure_linen": {"primary":"#2563EB","secondary":"#EFF6FF","accent":"#93C5FD","neutral_bg":"#FCFEFF","title_fg":"#FFFFFF"},
"mint_graphite": {"primary":"#1F2937","secondary":"#ECFDF5","accent":"#34D399","neutral_bg":"#FAFEFC","title_fg":"#FFFFFF"},
"sepia_glow": {"primary":"#704214","secondary":"#FBF4EC","accent":"#F4A261","neutral_bg":"#FFFDFC","title_fg":"#FFFFFF"},
"violet_fog": {"primary":"#6D28D9","secondary":"#F5F3FF","accent":"#C4B5FD","neutral_bg":"#FCFBFF","title_fg":"#FFFFFF"},
"harbor_blue": {"primary":"#0F172A","secondary":"#EEF4FF","accent":"#38BDF8","neutral_bg":"#FBFDFF","title_fg":"#FFFFFF"},
"meadow_cream": {"primary":"#166534","secondary":"#F0FDF4","accent":"#4ADE80","neutral_bg":"#FCFFFD","title_fg":"#FFFFFF"},
"rosewood_sand": {"primary":"#7C2D12","secondary":"#FEF2F2","accent":"#FB7185","neutral_bg":"#FFFDFD","title_fg":"#FFFFFF"},
"opal_navy": {"primary":"#DBEAFE","secondary":"#FFFFFF","accent":"#1D4ED8","neutral_bg":"#FFFFFF","title_fg":"#132F5F"},
"amber_stone": {"primary":"#78350F","secondary":"#FFFBEB","accent":"#FBBF24","neutral_bg":"#FFFEF9","title_fg":"#FFFFFF"},
"spruce_milk": {"primary":"#14532D","secondary":"#F7FEF9","accent":"#86EFAC","neutral_bg":"#FDFFFD","title_fg":"#FFFFFF"},
"iris_shadow": {"primary":"#3730A3","secondary":"#EEF2FF","accent":"#818CF8","neutral_bg":"#FBFCFF","title_fg":"#FFFFFF"},
"graphite_rose": {"primary":"#374151","secondary":"#FFF1F2","accent":"#FB7185","neutral_bg":"#FFFDFD","title_fg":"#FFFFFF"},
"peacock_silver": {"primary":"#164E63","secondary":"#F0F9FF","accent":"#67E8F9","neutral_bg":"#FAFEFF","title_fg":"#FFFFFF"},
"linen_olive": {"primary":"#ECFCCB","secondary":"#FFFFFF","accent":"#65A30D","neutral_bg":"#FFFFFC","title_fg":"#3F6212"},
"mahogany_blush": {"primary":"#7F1D1D","secondary":"#FFF1F2","accent":"#FDA4AF","neutral_bg":"#FFFDFD","title_fg":"#FFFFFF"},
"frost_plum": {"primary":"#F3E8FF","secondary":"#FFFFFF","accent":"#9333EA","neutral_bg":"#FFFCFF","title_fg":"#4A1D75"},
"evergreen_slate": {"primary":"#064E3B","secondary":"#F0FDFA","accent":"#2DD4BF","neutral_bg":"#FBFEFD","title_fg":"#FFFFFF"},
"cinder_gold": {"primary":"#292524","secondary":"#FAF7F2","accent":"#EAB308","neutral_bg":"#FFFDF9","title_fg":"#FFFFFF"},
"sky_copper": {"primary":"#E0F2FE","secondary":"#FFFFFF","accent":"#B45309","neutral_bg":"#FFFFFF","title_fg":"#7C2D12"}
}

skeleton_profiles = {
    "academic_journal": {
        "guidance": "Render as a scholarly journal article. Single-column, restrained, precise, and publication-like.",
        "toc_policy": "never",
        "titles": ["centered_masthead","framed_title","split_header","stacked_label_title","mono_corner_title"],
        "sections": ["thin_rules","numbered_blocks","label_tabs"],
        "section_shells": ["pure_flow","framed_sections","inset_blocks"],
        "covers": ["journal_cover","centered_cover","framed_cover","narrow_column_cover","inset_panel_cover"],
        "summaries": ["none","summary_strip","side_note"],
        "dividers": ["hairline","accent_ticks","label_rules"],
        "lists": ["classic_bullets","numbered_steps","dash_lists"],
        "tables": ["academic_minimal","elegant_thin_line","engineering_sheet"],
        "rhythms": ["dense","balanced","airy"],
        "typographies": ["serif_formal","editorial_mix","sans_clean"],
        "palettes": ["navy_ice","forest_mist","graphite_blue","plum_stone","emerald_cream","paper_navy"]
    },
    "technical_whitepaper": {
        "guidance": "Render as a technical whitepaper. Structured, technical, readable, and report-like with strong hierarchy.",
        "toc_policy": "conditional",
        "titles": ["top_banner","cover_block","split_header","framed_title","stacked_label_title","dual_band_title","ribbon_title"],
        "sections": ["numbered_blocks","thin_rules","left_bars","label_tabs"],
        "section_shells": ["pure_flow","mixed_flow_summary","framed_sections","soft_panels"],
        "covers": ["banded_cover","centered_cover","split_cover","layered_band_cover","left_spine_cover","inset_panel_cover"],
        "summaries": ["summary_strip","executive_box","metric_band","side_note"],
        "dividers": ["hairline","bold_bars","label_rules","accent_ticks"],
        "lists": ["numbered_steps","square_bullets","classic_bullets"],
        "tables": ["engineering_sheet","docs_table","academic_minimal","consulting_grid"],
        "rhythms": ["dense","balanced","airy"],
        "typographies": ["sans_clean","docs_ui","editorial_mix","serif_formal"],
        "palettes": ["graphite_blue","navy_ice","copper_sand","charcoal_cyan","teal_gray","slate_orange","ink_sky","mist_charcoal"]
    },
    "consulting_report": {
        "guidance": "Render as a consulting-style report. Decision-ready, executive-facing, and highly structured.",
        "toc_policy": "never",
        "titles": ["split_header","top_banner","framed_title","cover_block","dual_band_title","stacked_label_title","offset_kicker_title"],
        "sections": ["left_bars","label_tabs","numbered_blocks","thin_rules"],
        "section_shells": ["mixed_flow_summary","framed_sections","soft_panels","inset_blocks"],
        "covers": ["split_cover","banded_cover","framed_cover","asym_cover","left_spine_cover"],
        "summaries": ["executive_box","summary_strip","metric_band","side_note"],
        "dividers": ["bold_bars","label_rules","accent_ticks"],
        "lists": ["square_bullets","numbered_steps","accent_markers"],
        "tables": ["consulting_grid","elegant_thin_line","docs_table"],
        "rhythms": ["balanced","airy","luxurious"],
        "typographies": ["sans_clean","proposal_luxury","editorial_mix"],
        "palettes": ["burgundy_gold","slate_orange","graphite_blue","ivory_bronze","plum_stone","stone_amber","sand_black"]
    },
    "editorial_feature": {
        "guidance": "Render as an editorial feature. Long-form, expressive, spacious, and visually narrative.",
        "toc_policy": "never",
        "titles": ["hero_title","split_header","cover_block","centered_masthead","editorial_kicker_title","offset_kicker_title","ribbon_title"],
        "sections": ["large_chapter_breaks","alternating_bands","left_bars","thin_rules"],
        "section_shells": ["chapter_sheets","inset_blocks","mixed_flow_summary","pure_flow"],
        "covers": ["editorial_cover","centered_cover","split_cover","asym_cover","narrow_column_cover","top_ribbon_cover"],
        "summaries": ["quote_pullout","summary_strip","side_note","none"],
        "dividers": ["band_breaks","accent_ticks","hairline","corner_marks"],
        "lists": ["dash_lists","accent_markers","classic_bullets"],
        "tables": ["elegant_thin_line","academic_minimal","consulting_grid"],
        "rhythms": ["airy","luxurious","balanced"],
        "typographies": ["editorial_mix","serif_formal","proposal_luxury","sans_clean"],
        "palettes": ["sand_ink","plum_stone","ivory_bronze","burgundy_gold","forest_mist","clay_linen","sage_paper"]
    },
    "saas_documentation": {
        "guidance": "Render as SaaS or product documentation. Precise, modular, compact-to-balanced, and docs-like.",
        "toc_policy": "allowed",
        "titles": ["top_banner","split_header","framed_title","ribbon_title","stacked_label_title","mono_corner_title"],
        "sections": ["label_tabs","numbered_blocks","thin_rules","alternating_bands"],
        "section_shells": ["soft_panels","mixed_flow_summary","pure_flow","framed_sections"],
        "covers": ["banded_cover","split_cover","framed_cover","layered_band_cover","left_spine_cover","top_ribbon_cover"],
        "summaries": ["metric_band","summary_strip","executive_box","none"],
        "dividers": ["label_rules","hairline","band_breaks","accent_ticks"],
        "lists": ["square_bullets","numbered_steps","accent_markers"],
        "tables": ["docs_table","consulting_grid","engineering_sheet"],
        "rhythms": ["dense","balanced","airy"],
        "typographies": ["docs_ui","sans_clean","editorial_mix"],
        "palettes": ["charcoal_cyan","teal_gray","graphite_blue","navy_ice","slate_orange","forest_mist","ink_sky","midnight_lime"]
    },
    "premium_proposal": {
        "guidance": "Render as a premium proposal or board-ready submission. Elegant, quiet, and high-whitespace.",
        "toc_policy": "never",
        "titles": ["cover_block","framed_title","hero_title","split_header","offset_kicker_title","stacked_label_title","editorial_kicker_title"],
        "sections": ["thin_rules","left_bars","large_chapter_breaks","label_tabs"],
        "section_shells": ["framed_sections","chapter_sheets","mixed_flow_summary","inset_blocks"],
        "covers": ["framed_cover","centered_cover","split_cover","inset_panel_cover","asym_cover"],
        "summaries": ["executive_box","summary_strip","none","side_note"],
        "dividers": ["hairline","corner_marks","label_rules","accent_ticks"],
        "lists": ["dash_lists","accent_markers","classic_bullets"],
        "tables": ["elegant_thin_line","consulting_grid","academic_minimal"],
        "rhythms": ["airy","luxurious","balanced"],
        "typographies": ["proposal_luxury","editorial_mix","sans_clean","serif_formal"],
        "palettes": ["ivory_bronze","burgundy_gold","plum_stone","sand_ink","copper_sand","stone_amber","sand_black"]
    },
    "annual_report": {
        "guidance": "Render as an annual-report-like long document. Formal, sectioned, and institution-grade.",
        "toc_policy": "conditional",
        "titles": ["top_banner","split_header","centered_masthead","cover_block","dual_band_title","stacked_label_title"],
        "sections": ["alternating_bands","numbered_blocks","left_bars","thin_rules"],
        "section_shells": ["chapter_sheets","framed_sections","mixed_flow_summary","soft_panels"],
        "covers": ["banded_cover","centered_cover","split_cover","layered_band_cover","left_spine_cover","inset_panel_cover"],
        "summaries": ["metric_band","summary_strip","executive_box","none"],
        "dividers": ["band_breaks","bold_bars","label_rules","hairline"],
        "lists": ["square_bullets","numbered_steps","classic_bullets"],
        "tables": ["consulting_grid","elegant_thin_line","docs_table"],
        "rhythms": ["balanced","airy","luxurious"],
        "typographies": ["sans_clean","proposal_luxury","serif_formal","editorial_mix"],
        "palettes": ["navy_ice","slate_orange","emerald_cream","graphite_blue","burgundy_gold","charcoal_cyan","sage_paper","paper_navy"]
    },
    "strategy_memo": {
        "guidance": "Render as a strategy memo. High information density, concise hierarchy, and executive clarity.",
        "toc_policy": "never",
        "titles": ["top_banner","split_header","framed_title","mono_corner_title","stacked_label_title","ribbon_title"],
        "sections": ["label_tabs","left_bars","numbered_blocks","thin_rules"],
        "section_shells": ["pure_flow","mixed_flow_summary","soft_panels","framed_sections"],
        "covers": ["banded_cover","split_cover","framed_cover","left_spine_cover","narrow_column_cover"],
        "summaries": ["summary_strip","executive_box","metric_band","none"],
        "dividers": ["bold_bars","label_rules","hairline"],
        "lists": ["numbered_steps","square_bullets","accent_markers","dash_lists"],
        "tables": ["consulting_grid","docs_table","elegant_thin_line"],
        "rhythms": ["dense","balanced","airy"],
        "typographies": ["sans_clean","docs_ui","proposal_luxury"],
        "palettes": ["graphite_blue","slate_orange","burgundy_gold","charcoal_cyan","plum_stone","mist_charcoal","paper_navy"]
    },
    "engineering_dossier": {
        "guidance": "Render as an engineering dossier. Technical, archival, and specification-oriented.",
        "toc_policy": "conditional",
        "titles": ["framed_title","top_banner","split_header","centered_masthead","mono_corner_title","stacked_label_title","dual_band_title"],
        "sections": ["numbered_blocks","left_bars","thin_rules","label_tabs"],
        "section_shells": ["framed_sections","pure_flow","soft_panels","mixed_flow_summary"],
        "covers": ["framed_cover","banded_cover","journal_cover","left_spine_cover","inset_panel_cover"],
        "summaries": ["side_note","summary_strip","none","metric_band"],
        "dividers": ["hairline","bold_bars","label_rules"],
        "lists": ["numbered_steps","square_bullets","classic_bullets"],
        "tables": ["engineering_sheet","academic_minimal","docs_table","consulting_grid"],
        "rhythms": ["dense","balanced","airy"],
        "typographies": ["sans_clean","docs_ui","serif_formal"],
        "palettes": ["copper_sand","graphite_blue","charcoal_cyan","navy_ice","teal_gray","ink_sky","mist_charcoal"]
    },
    "brochure_report": {
        "guidance": "Render as a brochure-report hybrid. Brand-forward, polished, and presentation-oriented but still readable as a document.",
        "toc_policy": "never",
        "titles": ["hero_title","cover_block","split_header","framed_title","editorial_kicker_title","offset_kicker_title","dual_band_title"],
        "sections": ["alternating_bands","large_chapter_breaks","label_tabs","left_bars"],
        "section_shells": ["chapter_sheets","soft_panels","inset_blocks","mixed_flow_summary"],
        "covers": ["editorial_cover","centered_cover","framed_cover","layered_band_cover","asym_cover","top_ribbon_cover"],
        "summaries": ["quote_pullout","metric_band","summary_strip","executive_box"],
        "dividers": ["band_breaks","corner_marks","accent_ticks","label_rules"],
        "lists": ["accent_markers","dash_lists","classic_bullets"],
        "tables": ["elegant_thin_line","consulting_grid","docs_table"],
        "rhythms": ["airy","luxurious","balanced"],
        "typographies": ["proposal_luxury","editorial_mix","sans_clean"],
        "palettes": ["emerald_cream","plum_stone","sand_ink","burgundy_gold","teal_gray","ivory_bronze","clay_linen","sage_paper"]
    }
}

family_map = {k: v for k, v in skeleton_profiles.items()}

title_decoration_compat = {
    "academic_journal": ["none", "overline_label", "underline_rule", "left_rule", "corner_brackets", "micro_kicker"],
    "technical_whitepaper": ["none", "overline_label", "underline_rule", "left_rule", "boxed_eyebrow", "micro_kicker", "accent_chip"],
    "consulting_report": ["none", "overline_label", "underline_rule", "left_rule", "boxed_eyebrow", "accent_chip"],
    "editorial_feature": ["none", "overline_label", "underline_rule", "left_rule", "corner_brackets", "micro_kicker", "accent_chip"],
    "saas_documentation": ["none", "overline_label", "underline_rule", "left_rule", "boxed_eyebrow", "accent_chip"],
    "premium_proposal": ["none", "overline_label", "underline_rule", "corner_brackets", "boxed_eyebrow", "micro_kicker"],
    "annual_report": ["none", "overline_label", "underline_rule", "left_rule", "boxed_eyebrow", "accent_chip"],
    "strategy_memo": ["none", "overline_label", "underline_rule", "left_rule", "boxed_eyebrow", "accent_chip"],
    "engineering_dossier": ["none", "overline_label", "underline_rule", "left_rule", "corner_brackets", "boxed_eyebrow"],
    "brochure_report": ["none", "overline_label", "underline_rule", "left_rule", "corner_brackets", "micro_kicker", "accent_chip"]
}

for _decoration_values in title_decoration_compat.values():
    if "restrained_geometry" not in _decoration_values:
        _decoration_values.append("restrained_geometry")


subtitle_compat = {
    "academic_journal": [
        "none", "short_descriptor", "institutional_subtitle", "concise_scope_line",
        "document_type_line", "methodology_line", "evidence_line", "technical_depth_line",
        "minimalist_meta_line", "audience_line"
    ],
    "technical_whitepaper": [
        "none", "short_descriptor", "two_part_descriptor", "institutional_subtitle", "concise_scope_line",
        "industry_scope_line", "issue_focus_line", "value_statement", "methodology_line",
        "audience_line", "document_type_line", "status_line", "technical_depth_line",
        "business_bridge_line", "evidence_line", "design_intent_line", "numeric_signal_line"
    ],
    "consulting_report": [
        "none", "short_descriptor", "two_part_descriptor", "institutional_subtitle", "concise_scope_line",
        "industry_scope_line", "region_context_line", "issue_focus_line", "value_statement",
        "time_horizon_line", "audience_line", "document_type_line", "status_line",
        "contrast_subline", "outcome_hint_line", "dual_phrase_line", "strategic_subline",
        "business_bridge_line", "risk_focus_line", "capability_line", "programmatic_line"
    ],
    "editorial_feature": [
        "none", "short_descriptor", "thin_kicker_line", "concise_scope_line",
        "region_context_line", "issue_focus_line", "value_statement", "question_subline",
        "action_subline", "scenario_subline", "strategic_subline", "dual_phrase_line",
        "outcome_hint_line", "contrast_subline"
    ],
    "saas_documentation": [
        "none", "short_descriptor", "two_part_descriptor", "concise_scope_line",
        "industry_scope_line", "issue_focus_line", "methodology_line", "audience_line",
        "document_type_line", "status_line", "technical_depth_line", "business_bridge_line",
        "capability_line", "programmatic_line", "design_intent_line", "numeric_signal_line"
    ],
    "premium_proposal": [
        "none", "short_descriptor", "two_part_descriptor", "institutional_subtitle",
        "value_statement", "time_horizon_line", "audience_line", "document_type_line",
        "status_line", "outcome_hint_line", "dual_phrase_line", "strategic_subline",
        "business_bridge_line", "risk_focus_line", "capability_line", "design_intent_line"
    ],
    "annual_report": [
        "none", "short_descriptor", "two_part_descriptor", "institutional_subtitle", "concise_scope_line",
        "industry_scope_line", "region_context_line", "value_statement", "time_horizon_line",
        "audience_line", "document_type_line", "status_line", "numeric_signal_line",
        "outcome_hint_line", "dual_phrase_line", "strategic_subline", "business_bridge_line",
        "capability_line", "programmatic_line", "evidence_line"
    ],
    "strategy_memo": [
        "none", "short_descriptor", "two_part_descriptor", "concise_scope_line",
        "issue_focus_line", "value_statement", "time_horizon_line", "audience_line",
        "document_type_line", "status_line", "contrast_subline", "action_subline",
        "strategic_subline", "business_bridge_line", "risk_focus_line", "capability_line",
        "programmatic_line", "numeric_signal_line"
    ],
    "engineering_dossier": [
        "none", "short_descriptor", "institutional_subtitle", "concise_scope_line",
        "issue_focus_line", "methodology_line", "audience_line", "document_type_line",
        "status_line", "technical_depth_line", "risk_focus_line", "evidence_line",
        "design_intent_line", "numeric_signal_line", "minimalist_meta_line"
    ],
    "brochure_report": [
        "none", "short_descriptor", "thin_kicker_line", "two_part_descriptor", "concise_scope_line",
        "industry_scope_line", "region_context_line", "value_statement", "outcome_hint_line",
        "dual_phrase_line", "question_subline", "action_subline", "scenario_subline",
        "strategic_subline", "business_bridge_line", "capability_line"
    ]
}

title_scale_compat = {
    "academic_journal": ["restrained", "standard", "assertive"],
    "technical_whitepaper": ["standard", "assertive", "compressed_large"],
    "consulting_report": ["standard", "assertive", "compressed_large"],
    "editorial_feature": ["assertive", "oversized", "compressed_large", "standard"],
    "saas_documentation": ["restrained", "standard", "assertive"],
    "premium_proposal": ["standard", "assertive", "oversized", "compressed_large"],
    "annual_report": ["standard", "assertive", "compressed_large"],
    "strategy_memo": ["restrained", "standard", "assertive"],
    "engineering_dossier": ["restrained", "standard", "assertive"],
    "brochure_report": ["assertive", "oversized", "compressed_large", "standard"]
}

title_alignment_compat = {
    "academic_journal": ["centered", "left", "narrow_column", "split"],
    "technical_whitepaper": ["left", "split", "offset_left", "narrow_column"],
    "consulting_report": ["left", "split", "offset_left"],
    "editorial_feature": ["centered", "left", "offset_left", "narrow_column", "split"],
    "saas_documentation": ["left", "split", "narrow_column"],
    "premium_proposal": ["centered", "left", "offset_left", "narrow_column"],
    "annual_report": ["centered", "left", "split", "narrow_column"],
    "strategy_memo": ["left", "split", "narrow_column"],
    "engineering_dossier": ["left", "centered", "split", "narrow_column"],
    "brochure_report": ["centered", "left", "offset_left", "split", "narrow_column"]
}

title_surface_compat = {
    "academic_journal": ["plain", "soft_tint", "framed_panel"],
    "technical_whitepaper": ["plain", "soft_tint", "solid_band", "framed_panel", "tinted_card", "high_contrast_block"],
    "consulting_report": ["soft_tint", "solid_band", "framed_panel", "tinted_card", "high_contrast_block"],
    "editorial_feature": ["plain", "soft_tint", "solid_band", "tinted_card", "high_contrast_block"],
    "saas_documentation": ["plain", "soft_tint", "solid_band", "tinted_card", "high_contrast_block"],
    "premium_proposal": ["plain", "soft_tint", "framed_panel", "tinted_card", "high_contrast_block"],
    "annual_report": ["soft_tint", "solid_band", "framed_panel", "tinted_card", "high_contrast_block"],
    "strategy_memo": ["plain", "soft_tint", "solid_band", "framed_panel", "high_contrast_block"],
    "engineering_dossier": ["plain", "soft_tint", "framed_panel", "high_contrast_block"],
    "brochure_report": ["soft_tint", "solid_band", "framed_panel", "tinted_card", "high_contrast_block"]
}

for _surface_values in title_surface_compat.values():
    if "plain" not in _surface_values:
        _surface_values.insert(0, "plain")


cover_frame_compat = {
    "academic_journal": ["none", "thin_outline", "double_rule", "inset_panel"],
    "technical_whitepaper": ["none", "thin_outline", "double_rule", "side_spine", "top_band", "inset_panel"],
    "consulting_report": ["none", "thin_outline", "double_rule", "side_spine", "top_band", "inset_panel"],
    "editorial_feature": ["none", "thin_outline", "side_spine", "top_band", "inset_panel"],
    "saas_documentation": ["none", "thin_outline", "side_spine", "top_band", "inset_panel"],
    "premium_proposal": ["none", "thin_outline", "double_rule", "top_band", "inset_panel"],
    "annual_report": ["none", "thin_outline", "double_rule", "side_spine", "top_band", "inset_panel"],
    "strategy_memo": ["none", "thin_outline", "side_spine", "top_band", "inset_panel"],
    "engineering_dossier": ["none", "thin_outline", "double_rule", "side_spine", "inset_panel"],
    "brochure_report": ["none", "thin_outline", "top_band", "side_spine", "inset_panel"]
}

title_accent_compat = {
    "academic_journal": ["none", "divider_accent", "subtitle_accent"],
    "technical_whitepaper": ["none", "accent_word", "kicker_accent", "divider_accent", "border_accent", "subtitle_accent"],
    "consulting_report": ["none", "accent_word", "kicker_accent", "divider_accent", "border_accent", "subtitle_accent"],
    "editorial_feature": ["none", "accent_word", "kicker_accent", "divider_accent", "subtitle_accent", "border_accent"],
    "saas_documentation": ["none", "kicker_accent", "divider_accent", "border_accent", "subtitle_accent"],
    "premium_proposal": ["none", "accent_word", "kicker_accent", "divider_accent", "border_accent", "subtitle_accent"],
    "annual_report": ["none", "accent_word", "kicker_accent", "divider_accent", "border_accent", "subtitle_accent"],
    "strategy_memo": ["none", "kicker_accent", "divider_accent", "border_accent", "subtitle_accent"],
    "engineering_dossier": ["none", "divider_accent", "border_accent", "subtitle_accent"],
    "brochure_report": ["none", "accent_word", "kicker_accent", "divider_accent", "subtitle_accent", "border_accent"]
}

title_case_compat = {
    "academic_journal": ["title_case", "sentence_case", "uppercase_short_only", "small_caps_feel"],
    "technical_whitepaper": ["title_case", "sentence_case", "uppercase_short_only"],
    "consulting_report": ["title_case", "sentence_case", "uppercase_short_only"],
    "editorial_feature": ["title_case", "sentence_case", "uppercase_short_only", "small_caps_feel"],
    "saas_documentation": ["title_case", "sentence_case", "uppercase_short_only"],
    "premium_proposal": ["title_case", "sentence_case", "uppercase_short_only", "small_caps_feel"],
    "annual_report": ["title_case", "sentence_case", "uppercase_short_only"],
    "strategy_memo": ["title_case", "sentence_case", "uppercase_short_only"],
    "engineering_dossier": ["title_case", "sentence_case", "uppercase_short_only", "small_caps_feel"],
    "brochure_report": ["title_case", "sentence_case", "uppercase_short_only", "small_caps_feel"]
}

surface_title_fg_overrides = {
    "plain": None,
    "soft_tint": None,
    "solid_band": None,
    "framed_panel": None,
    "tinted_card": None,
    "high_contrast_block": "auto"
}

alias_map = {
    "academic": "academic_journal",
    "journal": "academic_journal",
    "technical": "technical_whitepaper",
    "whitepaper": "technical_whitepaper",
    "white_paper": "technical_whitepaper",
    "consulting": "consulting_report",
    "editorial": "editorial_feature",
    "feature": "editorial_feature",
    "saas": "saas_documentation",
    "documentation": "saas_documentation",
    "docs": "saas_documentation",
    "proposal": "premium_proposal",
    "premium": "premium_proposal",
    "annual": "annual_report",
    "annualreport": "annual_report",
    "memo": "strategy_memo",
    "strategy": "strategy_memo",
    "engineering": "engineering_dossier",
    "dossier": "engineering_dossier",
    "brochure": "brochure_report",
    "brochure-report": "brochure_report",
    "brochure_report": "brochure_report"
}

def normalize_override(value: str) -> str:
    normalized = (value or "").strip().lower().replace("-", "_").replace(" ", "_")
    return alias_map.get(normalized, normalized)


STYLE_REGISTRY = {
    "title_systems": title_systems,
    "section_openings": section_openings,
    "section_shells": section_shells,
    "cover_layouts": cover_layouts,
    "summary_treatments": summary_treatments,
    "divider_systems": divider_systems,
    "list_treatments": list_treatments,
    "table_styles": table_styles,
    "spacing_rhythms": spacing_rhythms,
    "page_side_margins": page_side_margins,
    "page_side_margin_compat": page_side_margin_compat,
    "typography_modes": typography_modes,
    "title_decoration_modes": title_decoration_modes,
    "title_decoration_weights": title_decoration_weights,
    "restrained_geometry_motifs": restrained_geometry_motifs,
    "geometry_motif_placement_pools": geometry_motif_placement_pools,
    "geometry_placement_guidance": geometry_placement_guidance,
    "geometry_motif_families": geometry_motif_families,
    "title_system_blocked_geometry_families": title_system_blocked_geometry_families,
    "subtitle_modes": subtitle_modes,
    "title_scale_modes": title_scale_modes,
    "title_alignment_modes": title_alignment_modes,
    "title_surface_modes": title_surface_modes,
    "title_container_modes": title_container_modes,
    "cover_frame_modes": cover_frame_modes,
    "title_accent_modes": title_accent_modes,
    "title_case_modes": title_case_modes,
    "palettes": palettes,
    "skeleton_profiles": skeleton_profiles,
    "family_map": family_map,
    "title_decoration_compat": title_decoration_compat,
    "subtitle_compat": subtitle_compat,
    "title_scale_compat": title_scale_compat,
    "title_alignment_compat": title_alignment_compat,
    "title_surface_compat": title_surface_compat,
    "cover_frame_compat": cover_frame_compat,
    "title_accent_compat": title_accent_compat,
    "title_case_compat": title_case_compat,
    "surface_title_fg_overrides": surface_title_fg_overrides,
}

STYLE_ID_FIELDS = [
    "skeleton", "cover_layout", "cover_frame_mode", "title_system", "title_decoration_mode", "restrained_geometry_motif", "restrained_geometry_placement",
    "subtitle_mode", "title_scale_mode", "title_alignment_mode", "title_surface_mode",
    "title_container_mode",
    "title_accent_mode", "title_case_mode", "section_opening", "section_shell",
    "summary_treatment", "divider_system", "list_treatment", "table_style", "spacing_rhythm", "page_side_margin",
    "typography_mode", "palette_name",
]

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
    "palette_name", "primary", "secondary", "accent", "neutral_bg", "title_fg", "toc_policy",
]



dimension_alias_map = {
    "style_override": {
        "随机骨架": "",
        "学术期刊风": "academic_journal",
        "技术白皮书风": "technical_whitepaper",
        "咨询报告风": "consulting_report",
        "编辑特稿风": "editorial_feature",
        "SaaS 文档风": "saas_documentation",
        "高端提案风": "premium_proposal",
        "年报文档风": "annual_report",
        "战略备忘录风": "strategy_memo",
        "工程档案风": "engineering_dossier",
        "宣传报告风": "brochure_report",
    },
    "section_opening": {
        "随机": "",
        "细线分隔": "thin_rules",
        "大章节断点": "large_chapter_breaks",
        "左侧竖条": "left_bars",
        "标签页签": "label_tabs",
        "交替色带": "alternating_bands",
        "编号块开场": "numbered_blocks",
    },
    "section_shell": {
        "随机": "",
        "纯正文流": "pure_flow",
        "柔和面板": "soft_panels",
        "混合摘要流": "mixed_flow_summary",
        "边框章节": "framed_sections",
        "内嵌内容块": "inset_blocks",
        "章节页样式": "chapter_sheets",
    },
    "cover_layout": {
        "随机": "",
        "期刊页眉封面": "journal_cover",
        "横带封面": "banded_cover",
        "居中封面": "centered_cover",
        "分栏封面": "split_cover",
        "编辑特稿封面": "editorial_cover",
        "边框封面": "framed_cover",
        "左脊封面": "left_spine_cover",
        "顶部丝带封面": "top_ribbon_cover",
        "内嵌面板封面": "inset_panel_cover",
        "非对称封面": "asym_cover",
        "窄栏封面": "narrow_column_cover",
        "分层横带封面": "layered_band_cover",
    },
    "summary_treatment": {
        "随机": "",
        "无摘要模块": "none",
        "摘要横条": "summary_strip",
        "执行摘要框": "executive_box",
        "引文式摘要": "quote_pullout",
        "指标横带": "metric_band",
        "侧边注释摘要": "side_note",
    },
    "divider_system": {
        "随机": "",
        "细线分隔": "hairline",
        "粗条分隔": "bold_bars",
        "强调刻度": "accent_ticks",
        "标签分隔线": "label_rules",
        "色带分隔": "band_breaks",
        "角标分隔": "corner_marks",
    },
    "list_treatment": {
        "随机": "",
        "经典圆点": "classic_bullets",
        "方形圆点": "square_bullets",
        "编号步骤": "numbered_steps",
        "短横线列表": "dash_lists",
        "强调色标记": "accent_markers",
    },
    "table_style": {
        "随机": "",
        "学术极简表": "academic_minimal",
        "咨询网格表": "consulting_grid",
        "文档型表格": "docs_table",
        "细线优雅表": "elegant_thin_line",
        "工程矩阵表": "engineering_sheet",
    },
    "spacing_rhythm": {
        "随机": "",
        "紧凑": "dense",
        "平衡": "balanced",
        "疏朗": "airy",
        "宽奢": "luxurious",
    },
    "typography_mode": {
        "随机": "",
        "正式衬线体": "serif_formal",
        "现代无衬线体": "sans_clean",
        "编辑混排体": "editorial_mix",
        "文档界面体": "docs_ui",
        "提案高级体": "proposal_luxury",
    },
    "title_decoration_mode": {
        "随机": "",
        "无装饰": "none",
        "上方标签": "overline_label",
        "下划线": "underline_rule",
        "左侧引导线": "left_rule",
        "角括号": "corner_brackets",
        "盒状眉题": "boxed_eyebrow",
        "微型引导语": "micro_kicker",
        "强调色标签": "accent_chip",
        "克制几何装饰": "restrained_geometry",
    },
    "subtitle_mode": {
        "随机": "",
        "无副标题": "none",
        "简短说明副标题": "short_descriptor",
        "双短语副标题": "two_part_descriptor",
        "细引导线副标题": "thin_kicker_line",
        "机构说明副标题": "institutional_subtitle",
        "聚焦范围副标题": "concise_scope_line",
        "行业范围副标题": "industry_scope_line",
        "区域背景副标题": "region_context_line",
        "问题聚焦副标题": "issue_focus_line",
        "价值陈述副标题": "value_statement",
        "方法路线副标题": "methodology_line",
        "阶段视角副标题": "time_horizon_line",
        "受众说明副标题": "audience_line",
        "文档类型副标题": "document_type_line",
        "状态说明副标题": "status_line",
        "合规语气副标题": "compliance_line",
        "对比式副标题": "contrast_subline",
        "数字信号副标题": "numeric_signal_line",
        "结果提示副标题": "outcome_hint_line",
        "极简元信息副标题": "minimalist_meta_line",
        "双分句副标题": "dual_phrase_line",
        "提问式副标题": "question_subline",
        "行动式副标题": "action_subline",
        "场景式副标题": "scenario_subline",
        "战略语气副标题": "strategic_subline",
        "技术深度副标题": "technical_depth_line",
        "业务桥接副标题": "business_bridge_line",
        "风险聚焦副标题": "risk_focus_line",
        "能力建设副标题": "capability_line",
        "项目化副标题": "programmatic_line",
        "证据导向副标题": "evidence_line",
        "设计意图副标题": "design_intent_line",
    },
    "title_scale_mode": {
        "随机": "",
        "克制": "restrained",
        "标准": "standard",
        "强化": "assertive",
        "超大": "oversized",
        "压缩大标题": "compressed_large",
    },
    "title_alignment_mode": {
        "随机": "",
        "居中对齐": "centered",
        "左对齐": "left",
        "分栏对齐": "split",
        "左偏移对齐": "offset_left",
        "窄栏对齐": "narrow_column",
    },
    "title_surface_mode": {
        "随机": "",
        "白色": "plain",
        "彩色": "color",
        "纯白背景": "plain",
        "浅色底面": "soft_tint",
        "实色横带": "solid_band",
        "边框面板": "framed_panel",
        "浅色卡片": "tinted_card",
        "高对比块面": "high_contrast_block",
    },
    "title_container_mode": {
        "随机": "",
        "无内层容器": "none",
        "嵌入卡片": "embedded_card",
        "内嵌面板": "inset_panel",
        "附着摘要条": "summary_attached",
    },
    "cover_frame_mode": {
        "随机": "",
        "无边框": "none",
        "细描边框": "thin_outline",
        "双线边框": "double_rule",
        "侧脊边框": "side_spine",
        "顶部横带边框": "top_band",
        "内嵌面板边框": "inset_panel",
    },
    "title_accent_mode": {
        "随机": "",
        "无强调": "none",
        "强调关键词": "accent_word",
        "强调眉题": "kicker_accent",
        "强调分隔线": "divider_accent",
        "强调副标题": "subtitle_accent",
        "强调边框": "border_accent",
    },
    "title_case_mode": {
        "随机": "",
        "标题式大小写": "title_case",
        "句式大小写": "sentence_case",
        "仅短标签大写": "uppercase_short_only",
        "小型大写风格": "small_caps_feel",
    },
    "body_column_mode": {
        "随机": "",
        "单列": "single_column",
        "双列": "double_column",
    },
    "palette_name": {
        "随机": "",
        "海军冰蓝": "navy_ice", "森林薄雾": "forest_mist", "勃艮第金": "burgundy_gold", "石墨蓝": "graphite_blue", "象牙青铜": "ivory_bronze", "板岩橙": "slate_orange", "青灰绿": "teal_gray", "铜砂棕": "copper_sand", "木炭青": "charcoal_cyan", "沙墨棕": "sand_ink",
        "祖母绿奶油": "emerald_cream", "李子石": "plum_stone", "石琥珀": "stone_amber", "墨空蓝": "ink_sky", "陶土亚麻": "clay_linen", "鼠尾草纸": "sage_paper", "午夜青柠": "midnight_lime", "雾木炭": "mist_charcoal", "纸海军": "paper_navy", "黑砂": "sand_black",
        "钴雾蓝": "cobalt_fog", "靛银": "indigo_silver", "钢青绿": "steel_teal", "暮珊瑚": "dusk_coral", "红宝灰": "ruby_ash", "胡桃奶油": "walnut_cream", "苔藓木炭": "moss_charcoal", "海洋板岩": "ocean_slate", "高山蓝": "alpine_blue", "雪松金": "cedar_gold",
        "玫瑰灰褐": "rose_taupe", "灰橄榄": "ash_olive", "霜丹宁": "frost_denim", "兰花烟": "orchid_smoke", "黑曜薄荷": "obsidian_mint", "酒纸红": "wine_paper", "丹宁砂": "denim_sand", "铁琥珀": "iron_amber", "松冰绿": "pine_ice", "海蓝亚麻": "marine_linen",
        "紫钢灰": "violet_steel", "赤陶雾": "terracotta_fog", "日蚀蓝": "eclipse_blue", "玉羊皮纸": "jade_parchment", "缟玛瑙铜": "onyx_copper", "珍珠墨": "pearl_ink", "冰川海军": "glacier_navy", "可可石": "cocoa_stone", "极光青": "aurora_teal", "余烬奶油": "ember_cream",
        "皇家李子": "royal_plum", "烟金": "smoke_gold", "浮木蓝": "driftwood_blue", "石油砂": "petrol_sand", "桑葚雾": "mulberry_mist", "橄榄亚麻": "olive_linen", "蓝宝纸": "sapphire_paper", "玄武青": "basalt_cyan", "暮丁香": "dusk_lilac", "栗灰棕": "chestnut_ash",
        "泻湖灰": "lagoon_gray", "乌鸦玫瑰": "raven_rose", "青铜霜": "bronze_frost", "松烟": "pine_smoke", "黄水晶墨": "citrine_ink", "燧石鼠尾草": "flint_sage", "深海泡沫": "deep_sea_foam", "月炭灰": "lunar_charcoal", "灰蓝纸": "ash_blue", "亚麻栗红": "linen_maroon",
        "风暴橄榄": "storm_olive", "北极钢": "arctic_steel", "陶青绿": "ceramic_teal", "黑香槟": "noir_champagne", "绯红霜": "crimson_frost", "天青亚麻": "azure_linen", "薄荷石墨": "mint_graphite", "棕褐微光": "sepia_glow", "紫雾": "violet_fog", "港湾蓝": "harbor_blue",
        "草甸奶油": "meadow_cream", "玫木砂": "rosewood_sand", "蛋白海军": "opal_navy", "琥珀石": "amber_stone", "云杉乳白": "spruce_milk", "鸢尾影": "iris_shadow", "石墨玫瑰": "graphite_rose", "孔雀银": "peacock_silver", "亚麻橄榄": "linen_olive", "桃花心木腮红": "mahogany_blush",
        "霜李子": "frost_plum", "常青板岩": "evergreen_slate", "煤金": "cinder_gold", "天空铜": "sky_copper",
    },
}


def normalize_dimension_choice(field_name: str, value: str = "") -> str:
    normalized = (value or "").strip()
    if normalized in ["", "随机", "随机骨架", "Random", "random"]:
        return ""
    alias_map = dimension_alias_map.get(field_name, {})
    return alias_map.get(normalized, normalized)



def main(
    style_override: str = "",
    title_style: str = "",
    section_opening: str = "",
    section_shell: str = "",
    cover_layout: str = "",
    summary_treatment: str = "",
    divider_system: str = "",
    list_treatment: str = "",
    table_style: str = "",
    spacing_rhythm: str = "",
    typography_mode: str = "",
    title_decoration_mode: str = "",
    subtitle_mode: str = "",
    title_scale_mode: str = "",
    title_alignment_mode: str = "",
    title_surface_mode: str = "",
    title_container_mode: str = "",
    cover_frame_mode: str = "",
    title_accent_mode: str = "",
    title_case_mode: str = "",
    palette_name: str = "",
    body_column_mode: str = "",
) -> dict:
    normalized_style_override = normalize_dimension_choice("style_override", style_override)
    skeleton = normalize_override(normalized_style_override)
    if skeleton not in family_map:
        skeleton = random.choice(list(skeleton_profiles.keys()))

    payload = {
        "skeleton": skeleton,
        "style_override": normalized_style_override,
        "title_style": title_style_alias_map.get((title_style or "").strip(), (title_style or "").strip()),
        "title_style_label": (title_style or "").strip(),
        "section_opening": normalize_dimension_choice("section_opening", section_opening),
        "section_shell": normalize_dimension_choice("section_shell", section_shell),
        "cover_layout": normalize_dimension_choice("cover_layout", cover_layout),
        "summary_treatment": normalize_dimension_choice("summary_treatment", summary_treatment),
        "divider_system": normalize_dimension_choice("divider_system", divider_system),
        "list_treatment": normalize_dimension_choice("list_treatment", list_treatment),
        "table_style": normalize_dimension_choice("table_style", table_style),
        "spacing_rhythm": normalize_dimension_choice("spacing_rhythm", spacing_rhythm),
        "typography_mode": normalize_dimension_choice("typography_mode", typography_mode),
        "title_decoration_mode": normalize_dimension_choice("title_decoration_mode", title_decoration_mode),
        "subtitle_mode": normalize_dimension_choice("subtitle_mode", subtitle_mode),
        "title_scale_mode": normalize_dimension_choice("title_scale_mode", title_scale_mode),
        "title_alignment_mode": normalize_dimension_choice("title_alignment_mode", title_alignment_mode),
        "title_surface_mode": normalize_dimension_choice("title_surface_mode", title_surface_mode),
        "title_container_mode": normalize_dimension_choice("title_container_mode", title_container_mode),
        "cover_frame_mode": normalize_dimension_choice("cover_frame_mode", cover_frame_mode),
        "title_accent_mode": normalize_dimension_choice("title_accent_mode", title_accent_mode),
        "title_case_mode": normalize_dimension_choice("title_case_mode", title_case_mode),
        "palette_name": normalize_dimension_choice("palette_name", palette_name),
        "body_column_mode": normalize_dimension_choice("body_column_mode", body_column_mode),
        "registry": STYLE_REGISTRY,
        "style_id_fields": STYLE_ID_FIELDS,
        "public_output_fields": PUBLIC_OUTPUT_FIELDS,
    }
    return {
        "skeleton": skeleton,
        "title_style": payload["title_style"],
        "title_style_label": payload["title_style_label"],
        "style_request_json": json.dumps(payload, ensure_ascii=False),
    }
