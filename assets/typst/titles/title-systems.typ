#import "subtitles.typ": render-subtitle
#import "surfaces.typ": render-title-surface
#import "containers.typ": render-title-container
#import "accents.typ": render-title-accent
#import "decorations.typ": render-title-decoration

#let _title-size(style) = {
  if style.title-scale-mode == "restrained" { 22pt }
  else if style.title-scale-mode == "standard" { 28pt }
  else if style.title-scale-mode == "assertive" { 34pt }
  else if style.title-scale-mode == "oversized" { 42pt }
  else if style.title-scale-mode == "compressed_large" { 36pt }
  else { panic("unknown title scale mode: " + style.title-scale-mode) }
}

#let _title-case(title, style) = {
  if style.title-case-mode == "title_case" { title }
  else if style.title-case-mode == "sentence_case" { title }
  else if style.title-case-mode == "uppercase_short_only" { title }
  else if style.title-case-mode == "small_caps_feel" { smallcaps(title) }
  else { panic("unknown title case mode: " + style.title-case-mode) }
}

#let _align-title(content, style) = {
  if style.title-alignment-mode == "centered" { align(center, content) }
  else if style.title-alignment-mode == "left" { align(left, content) }
  else if style.title-alignment-mode == "split" { grid(columns: (3fr, 1fr), gutter: 6mm, content, []) }
  else if style.title-alignment-mode == "offset_left" { block(width: 100%, inset: (left: 8mm), content) }
  else if style.title-alignment-mode == "narrow_column" { block(width: 100%, inset: (right: 22mm), content) }
  else { panic("unknown title alignment mode: " + style.title-alignment-mode) }
}

#let _stack(title, subtitle, style, label: none) = {
  let accented = render-title-accent(title, subtitle, style)
  [#if label != none { text(size: 7pt, weight: "bold", fill: style.accent, label); v(2mm) }
   #if accented.before != none { accented.before; v(2mm) }
   #text(size: _title-size(style), weight: "bold", fill: style.title-fg, accented.title)
   #if accented.subtitle != none { v(3mm); accented.subtitle }
   #if accented.after != none { v(3mm); accented.after }]
}

#let _system(title, subtitle, style, family, marker: none) = {
  let base = _stack(title, subtitle, style, label: marker)
  if family == "masthead" { block(width: 100%, above: 8mm, below: 7mm, align(center, base)) }
  else if family == "top-band" { [#rect(width: 100%, height: 4mm, fill: style.accent) #v(7mm) #base] }
  else if family == "short-band" { [#align(left, rect(width: 32%, height: 3mm, fill: style.accent)) #v(7mm) #base] }
  else if family == "offset-band" { [#align(right, rect(width: 28%, height: 4mm, fill: style.accent)) #v(7mm) #base] }
  else if family == "side-mark" { grid(columns: (3mm, 1fr), gutter: 6mm, rect(width: 3mm, height: 18mm, fill: style.accent), base) }
  else if family == "dual-band" { [#rect(width: 100%, height: 2mm, fill: style.primary) #v(1.5mm) #rect(width: 68%, height: 1mm, fill: style.accent) #v(7mm) #base] }
  else if family == "corner" { [#align(left, rect(width: 8mm, height: 8mm, fill: style.accent)) #v(5mm) #base] }
  else if family == "below-rule" { [#base #v(4mm) #line(length: 100%, stroke: 1.2pt + style.accent)] }
  else if family == "spine" { grid(columns: (5mm, 1fr), gutter: 6mm, rect(width: 5mm, height: 32mm, fill: style.primary), base) }
  else if family == "anchors" { [#grid(columns: (auto, 1fr, auto), rect(width: 4mm, height: 0.6pt, fill: style.accent), [], rect(width: 4mm, height: 0.6pt, fill: style.accent)) #v(3mm) #base #v(3mm) #grid(columns: (auto, 1fr, auto), rect(width: 4mm, height: 0.6pt, fill: style.accent), [], rect(width: 4mm, height: 0.6pt, fill: style.accent))] }
  else if family == "broken-frame" { block(width: 100%, inset: 4mm, stroke: (top: 0.5pt + style.accent, bottom: 0.5pt + style.accent), base) }
  else if family == "diagonal" { [#rotate(25deg, line(length: 8mm, stroke: 0.8pt + style.accent)) #v(3mm) #base] }
  else if family == "triangle-left" { [#polygon((0mm, 0mm), (7mm, 0mm), (0mm, 7mm), fill: style.accent) #v(5mm) #base] }
  else if family == "triangle-right" { [#align(right, polygon((0mm, 0mm), (7mm, 0mm), (7mm, 7mm), fill: style.accent)) #v(5mm) #base] }
  else if family == "hairline" { [#line(length: 16mm, stroke: 0.6pt + style.accent) #v(4mm) #base] }
  else if family == "angled-rule" { [#rotate(12deg, line(length: 16mm, stroke: 0.8pt + style.accent)) #v(4mm) #base] }
  else if family == "rectangle-marker" { [#rect(width: 7mm, height: 4mm, stroke: 0.7pt + style.accent) #v(4mm) #base] }
  else if family == "cover" { block(width: 100%, above: 20mm, below: 14mm, base) }
  else if family == "left-bleed" { grid(columns: (10mm, 1fr), gutter: 7mm, rect(width: 10mm, height: 44mm, fill: style.primary), base) }
  else if family == "split" { grid(columns: (3fr, 1fr), gutter: 8mm, base, align(right, text(size: 8pt, fill: style.secondary, [PROJECT REPORT]))) }
  else if family == "hero" { block(width: 100%, above: 14mm, below: 10mm, base) }
  else if family == "framed" { block(width: 100%, stroke: 0.8pt + style.primary, inset: 6mm, base) }
  else if family == "stacked" { block(width: 100%, base) }
  else if family == "offset" { block(width: 100%, inset: (left: 10mm), base) }
  else if family == "ribbon" { block(width: 100%, fill: style.primary, inset: 5mm, text(fill: white, base)) }
  else if family == "mono-corner" { block(width: 100%, inset: (left: 5mm, top: 3mm), stroke: (left: 0.7pt + style.primary, top: 0.7pt + style.primary), base) }
  else if family == "bands" { grid(rows: (auto, auto), row-gutter: 2mm, block(width: 100%, fill: style.primary, inset: 4mm, text(fill: white, base)), rect(width: 100%, height: 2mm, fill: style.accent)) }
  else if family == "editorial" { block(width: 100%, above: 8mm, below: 8mm, base) }
  else { panic("unknown internal title family: " + family) }
}

#let _dispatch-title-system(title, subtitle, style) = {
  if style.title-system == "centered_masthead" { _system(title, subtitle, style, "masthead") }
  else if style.title-system == "top_banner" { _system(title, subtitle, style, "top-band") }
  else if style.title-system == "top_bleed_spacing_title" { _system(title, subtitle, style, "top-band") }
  else if style.title-system == "top_short_bleed_title" { _system(title, subtitle, style, "short-band") }
  else if style.title-system == "top_offset_bleed_title" { _system(title, subtitle, style, "offset-band") }
  else if style.title-system == "side_short_bleed_title" { _system(title, subtitle, style, "side-mark") }
  else if style.title-system == "top_dual_bleed_title" { _system(title, subtitle, style, "dual-band") }
  else if style.title-system == "corner_bleed_title" { _system(title, subtitle, style, "corner") }
  else if style.title-system == "below_title_bleed_rule" { _system(title, subtitle, style, "below-rule") }
  else if style.title-system == "index_spine_bleed_title" { _system(title, subtitle, style, "spine") }
  else if style.title-system == "four_corner_anchor_title" { _system(title, subtitle, style, "anchors") }
  else if style.title-system == "broken_corner_frame_title" { _system(title, subtitle, style, "broken-frame") }
  else if style.title-system == "diagonal_corner_marks_title" { _system(title, subtitle, style, "diagonal") }
  else if style.title-system == "top_left_triangle_cut_title" { _system(title, subtitle, style, "triangle-left") }
  else if style.title-system == "top_right_triangle_pointer_title" { _system(title, subtitle, style, "triangle-right") }
  else if style.title-system == "geometric_hairline_title" { _system(title, subtitle, style, "hairline") }
  else if style.title-system == "angled_rule_title" { _system(title, subtitle, style, "angled-rule") }
  else if style.title-system == "offset_rectangle_marker_title" { _system(title, subtitle, style, "rectangle-marker") }
  else if style.title-system == "cover_block" { _system(title, subtitle, style, "cover") }
  else if style.title-system == "left_bleed_title" { _system(title, subtitle, style, "left-bleed") }
  else if style.title-system == "split_header" { _system(title, subtitle, style, "split") }
  else if style.title-system == "hero_title" { _system(title, subtitle, style, "hero") }
  else if style.title-system == "framed_title" { _system(title, subtitle, style, "framed") }
  else if style.title-system == "stacked_label_title" { _system(title, subtitle, style, "stacked", marker: "PROJECT REPORT") }
  else if style.title-system == "offset_kicker_title" { _system(title, subtitle, style, "offset", marker: "PROJECT REPORT") }
  else if style.title-system == "ribbon_title" { _system(title, subtitle, style, "ribbon") }
  else if style.title-system == "mono_corner_title" { _system(title, subtitle, style, "mono-corner") }
  else if style.title-system == "dual_band_title" { _system(title, subtitle, style, "bands") }
  else if style.title-system == "editorial_kicker_title" { _system(title, subtitle, style, "editorial", marker: "FEATURE") }
  else { panic("unknown title system: " + style.title-system) }
}

#let render-document-title(title, subtitle, style) = {
  let cased = _title-case(title, style)
  let sub = render-subtitle(subtitle, style)
  let system = _dispatch-title-system(cased, sub, style)
  let decorated = render-title-decoration(system, style)
  let surfaced = render-title-surface(decorated, style)
  let contained = render-title-container(surfaced, style)
  block(width: 100%, above: 5mm, below: 8mm, _align-title(contained, style))
}
