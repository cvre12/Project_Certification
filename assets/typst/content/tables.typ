#let _table(headers, rows, stroke, header-fill, stripe-fill: none) = {
  let cells = rows.flatten()
  table(
    columns: headers.len(),
    inset: (x: 2.5mm, y: 1.8mm),
    stroke: stroke,
    fill: (x, y) => if y == 0 { header-fill } else if stripe-fill != none and calc.odd(y) { stripe-fill } else { none },
    table.header(..headers.map(header => strong(header))),
    ..cells,
  )
}

#let render-table(headers, rows, style) = {
  if style.table-style == "academic_minimal" {
    _table(headers, rows, (x, y) => (top: if y == 0 { 0.8pt + style.primary } else { none }, bottom: 0.4pt + style.secondary), none)
  } else if style.table-style == "consulting_grid" {
    _table(headers, rows, 0.5pt + style.secondary, style.primary)
  } else if style.table-style == "docs_table" {
    _table(headers, rows, 0.4pt + style.secondary, style.neutral-bg, stripe-fill: style.neutral-bg)
  } else if style.table-style == "elegant_thin_line" {
    _table(headers, rows, 0.3pt + style.secondary, none)
  } else if style.table-style == "engineering_sheet" {
    _table(headers, rows, 0.7pt + style.primary, style.neutral-bg)
  } else {
    panic("unknown table style: " + style.table-style)
  }
}
