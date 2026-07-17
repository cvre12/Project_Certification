#let render-section-opening(number, title, style) = {
  if style.section-opening == "thin_rules" {
    block(above: 8mm, below: 4mm, [#line(length: 100%, stroke: 0.5pt + style.secondary) #v(2mm) #text(size: 16pt, weight: "bold", fill: style.primary, title)])
  } else if style.section-opening == "large_chapter_breaks" {
    block(above: 16mm, below: 7mm, [#text(size: 8pt, fill: style.accent, number) #v(4mm) #text(size: 24pt, weight: "bold", fill: style.primary, title)])
  } else if style.section-opening == "left_bars" {
    block(above: 9mm, below: 5mm, grid(columns: (2mm, 1fr), gutter: 4mm, rect(width: 2mm, height: 14mm, fill: style.accent), text(size: 18pt, weight: "bold", fill: style.primary, title)))
  } else if style.section-opening == "label_tabs" {
    block(above: 9mm, below: 5mm, [#box(fill: style.accent, inset: (x: 3mm, y: 1.5mm), text(size: 7pt, weight: "bold", fill: white, number)) #h(3mm) #text(size: 17pt, weight: "bold", title)])
  } else if style.section-opening == "alternating_bands" {
    block(above: 9mm, below: 5mm, width: 100%, fill: style.neutral-bg, inset: 4mm, text(size: 17pt, weight: "bold", fill: style.primary, title))
  } else if style.section-opening == "numbered_blocks" {
    block(above: 9mm, below: 5mm, grid(columns: (12mm, 1fr), gutter: 4mm, box(fill: style.primary, inset: 2mm, align(center + horizon, text(fill: white, weight: "bold", number))), text(size: 18pt, weight: "bold", fill: style.primary, title)))
  } else {
    panic("unknown section opening: " + style.section-opening)
  }
}
