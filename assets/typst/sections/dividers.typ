#let _rule(fill, thickness: 0.5pt) = line(length: 100%, stroke: thickness + fill)

#let render-divider(label, style) = {
  if style.divider-system == "hairline" {
    block(above: 5mm, below: 5mm, _rule(style.secondary, thickness: 0.4pt))
  } else if style.divider-system == "bold_bars" {
    block(above: 5mm, below: 5mm, _rule(style.primary, thickness: 2pt))
  } else if style.divider-system == "accent_ticks" {
    block(above: 5mm, below: 5mm, align(left, [#rect(width: 8mm, height: 1.2pt, fill: style.accent)]))
  } else if style.divider-system == "label_rules" {
    block(above: 5mm, below: 5mm, grid(columns: (auto, 1fr), gutter: 3mm, text(size: 7pt, weight: "bold", fill: style.accent, upper(label)), _rule(style.secondary)))
  } else if style.divider-system == "band_breaks" {
    block(above: 5mm, below: 5mm, rect(width: 100%, height: 3mm, fill: style.neutral-bg))
  } else if style.divider-system == "corner_marks" {
    block(above: 5mm, below: 5mm, grid(columns: (auto, 1fr, auto), rect(width: 4mm, height: 0.5pt, fill: style.accent), [], rect(width: 4mm, height: 0.5pt, fill: style.accent)))
  } else {
    panic("unknown divider system: " + style.divider-system)
  }
}
