#import "../sections/openings.typ": render-section-opening
#import "../sections/shells.typ": render-section-shell
#import "team-table.typ": render-team-table

#let _rhythm-gap(style) = {
  if style.spacing-rhythm == "dense" { 2mm }
  else if style.spacing-rhythm == "balanced" { 4mm }
  else if style.spacing-rhythm == "airy" { 6mm }
  else if style.spacing-rhythm == "luxurious" { 8mm }
  else { panic("unknown spacing rhythm: " + style.spacing-rhythm) }
}

#let _note-size(style) = {
  if style.typography-mode == "serif_formal" { 8.8pt }
  else if style.typography-mode == "sans_clean" { 8.6pt }
  else if style.typography-mode == "editorial_mix" { 9pt }
  else if style.typography-mode == "docs_ui" { 8.2pt }
  else if style.typography-mode == "proposal_luxury" { 9pt }
  else { panic("unknown typography mode: " + style.typography-mode) }
}

#let _divider-rule(style) = {
  if style.divider-system == "hairline" {
    line(length: 22mm, stroke: 0.4pt + style.secondary)
  } else if style.divider-system == "label_rules" {
    box(fill: style.primary, inset: (x: 2mm, y: 1mm), text(size: 6.8pt, fill: white, weight: "bold", "TEAM"))
  } else if style.divider-system == "accent_ticks" {
    line(length: 12mm, stroke: 0.7pt + style.accent)
  } else if style.divider-system == "bold_bars" {
    rect(width: 22mm, height: 1.8pt, fill: style.primary)
  } else if style.divider-system == "band_breaks" {
    rect(width: 22mm, height: 3mm, fill: style.neutral-bg)
  } else if style.divider-system == "corner_marks" {
    grid(columns: (auto, 6mm, auto), rect(width: 4mm, height: 0.5pt, fill: style.accent), [], rect(width: 4mm, height: 0.5pt, fill: style.accent))
  } else {
    panic("unknown divider system: " + style.divider-system)
  }
}

#let _context-strip(style) = {
  let note = [
    Visible responsibilities are kept with the frozen member order.
  ]
  if style.table-style == "academic_minimal" {
    block(width: 100%, below: _rhythm-gap(style), text(size: _note-size(style), fill: style.secondary, note))
  } else if style.table-style == "consulting_grid" {
    block(width: 100%, below: _rhythm-gap(style), fill: style.neutral-bg, inset: (x: 3mm, y: 2mm), text(size: _note-size(style), fill: style.primary, note))
  } else if style.table-style == "docs_table" {
    block(width: 100%, below: _rhythm-gap(style), stroke: (left: 1pt + style.accent), inset: (left: 3mm, y: 1.5mm), text(size: _note-size(style), fill: style.primary, note))
  } else if style.table-style == "elegant_thin_line" {
    block(width: 100%, below: _rhythm-gap(style), text(size: _note-size(style), fill: style.secondary, note))
  } else if style.table-style == "engineering_sheet" {
    block(width: 100%, below: _rhythm-gap(style), stroke: 0.4pt + style.secondary, inset: (x: 3mm, y: 2mm), text(size: _note-size(style), fill: style.primary, note))
  } else {
    panic("unknown table style: " + style.table-style)
  }
}

#let render-team-section(number, team, style) = {
  render-section-opening(number, "Team Composition", style)
  render-section-shell([
    #block(width: 100%)[
      #_divider-rule(style)
      #v(_rhythm-gap(style) / 2)
      #_context-strip(style)
      #render-team-table(team, style)
    ]
  ], style)
}
