#import "../titles/title-systems.typ": render-document-title
#import "compact.typ": render-compact-cover

#let cover-layout-is-compact(style) = {
  let layout = style.cover-layout
  (layout == "journal_cover" or layout == "split_cover" or layout == "asym_cover" or layout == "narrow_column_cover")
}

#let _cover-frame(content, style) = {
  if style.cover-frame-mode == "none" {
    content
  } else if style.cover-frame-mode == "thin_outline" {
    block(width: 100%, stroke: 0.6pt + style.secondary, inset: 6mm, content)
  } else if style.cover-frame-mode == "double_rule" {
    block(width: 100%, stroke: 1.5pt + style.primary, inset: 1.5mm, block(width: 100%, stroke: 0.4pt + style.primary, inset: 5mm, content))
  } else if style.cover-frame-mode == "side_spine" {
    grid(columns: (5mm, 1fr), gutter: 6mm, rect(width: 5mm, height: 58mm, fill: style.primary), content)
  } else if style.cover-frame-mode == "top_band" {
    [#rect(width: 100%, height: 4mm, fill: style.primary) #v(5mm) #content]
  } else if style.cover-frame-mode == "inset_panel" {
    block(width: 94%, fill: style.neutral-bg, inset: 6mm, content)
  } else {
    panic("unknown cover frame mode: " + style.cover-frame-mode)
  }
}

#let _cover-body(title, subtitle, meta, style, family) = {
  let title-block = render-document-title(title, subtitle, style)
  let meta-block = text(size: 8pt, fill: style.secondary, meta)
  if family == "journal" {
    block(width: 100%, above: 12mm, below: 12mm, [#title-block #line(length: 100%, stroke: 0.5pt + style.secondary) #v(3mm) #meta-block])
  } else if family == "banded" {
    [#rect(width: 100%, height: 8mm, fill: style.primary) #v(8mm) #title-block #v(5mm) #meta-block]
  } else if family == "centered" {
    block(width: 100%, above: 22mm, below: 18mm, align(center, [#title-block #v(6mm) #meta-block]))
  } else if family == "split" {
    grid(columns: (3fr, 1fr), gutter: 8mm, title-block, block(fill: style.neutral-bg, inset: 4mm, meta-block))
  } else if family == "editorial" {
    block(width: 100%, above: 16mm, below: 14mm, [#title-block #v(7mm) #meta-block])
  } else if family == "framed" {
    block(width: 100%, stroke: 0.8pt + style.primary, inset: 8mm, [#title-block #v(7mm) #meta-block])
  } else if family == "left-spine" {
    grid(columns: (8mm, 1fr), gutter: 8mm, rect(width: 8mm, height: 72mm, fill: style.primary), [#title-block #v(7mm) #meta-block])
  } else if family == "top-ribbon" {
    [#rect(width: 100%, height: 4mm, fill: style.accent) #v(8mm) #title-block #v(6mm) #meta-block]
  } else if family == "inset-panel" {
    block(width: 90%, fill: style.neutral-bg, inset: 8mm, [#title-block #v(6mm) #meta-block])
  } else if family == "asym" {
    grid(columns: (4fr, 2fr), gutter: 9mm, title-block, align(bottom, meta-block))
  } else if family == "narrow-column" {
    grid(columns: (3fr, 2fr), title-block, [])
    v(6mm)
    meta-block
  } else if family == "layered-band" {
    [#rect(width: 100%, height: 3mm, fill: style.secondary) #v(2mm) #block(width: 100%, fill: style.primary, inset: 6mm, title-block) #v(3mm) #block(width: 100%, fill: style.neutral-bg, inset: 3mm, meta-block)]
  } else {
    panic("unknown internal cover family: " + family)
  }
}

#let render-cover(title, subtitle, meta, style) = {
  let body = if style.cover-layout == "journal_cover" { render-compact-cover(title, subtitle, meta, style) }
  else if style.cover-layout == "banded_cover" { _cover-body(title, subtitle, meta, style, "banded") }
  else if style.cover-layout == "centered_cover" { _cover-body(title, subtitle, meta, style, "centered") }
  else if style.cover-layout == "split_cover" { render-compact-cover(title, subtitle, meta, style) }
  else if style.cover-layout == "editorial_cover" { _cover-body(title, subtitle, meta, style, "editorial") }
  else if style.cover-layout == "framed_cover" { _cover-body(title, subtitle, meta, style, "framed") }
  else if style.cover-layout == "left_spine_cover" { _cover-body(title, subtitle, meta, style, "left-spine") }
  else if style.cover-layout == "top_ribbon_cover" { _cover-body(title, subtitle, meta, style, "top-ribbon") }
  else if style.cover-layout == "inset_panel_cover" { _cover-body(title, subtitle, meta, style, "inset-panel") }
  else if style.cover-layout == "asym_cover" { render-compact-cover(title, subtitle, meta, style) }
  else if style.cover-layout == "narrow_column_cover" { render-compact-cover(title, subtitle, meta, style) }
  else if style.cover-layout == "layered_band_cover" { _cover-body(title, subtitle, meta, style, "layered-band") }
  else { panic("unknown cover layout: " + style.cover-layout) }
  _cover-frame(body, style)
}
