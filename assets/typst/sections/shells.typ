#let render-section-shell(body, style) = {
  if style.section-shell == "pure_flow" {
    block(above: 2mm, below: 5mm, body)
  } else if style.section-shell == "soft_panels" {
    block(above: 2mm, below: 5mm, width: 100%, fill: style.neutral-bg, radius: 1.5mm, inset: 4mm, body)
  } else if style.section-shell == "mixed_flow_summary" {
    block(above: 2mm, below: 5mm, [#line(length: 18mm, stroke: 1pt + style.accent) #v(2mm) #body])
  } else if style.section-shell == "framed_sections" {
    block(above: 2mm, below: 5mm, width: 100%, stroke: 0.5pt + style.secondary, inset: 4mm, body)
  } else if style.section-shell == "inset_blocks" {
    block(above: 2mm, below: 5mm, width: 94%, inset: (left: 5mm, right: 3mm, top: 3mm, bottom: 3mm), stroke: (left: 1.5pt + style.accent), body)
  } else if style.section-shell == "chapter_sheets" {
    block(above: 10mm, below: 10mm, width: 100%, inset: (y: 7mm), body)
  } else {
    panic("unknown section shell: " + style.section-shell)
  }
}

#let render-section(number, title, body, style) = {
  import "openings.typ": render-section-opening
  render-section-opening(number, title, style)
  render-section-shell(body, style)
}
