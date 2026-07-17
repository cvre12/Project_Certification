#import "../geometry/motifs.typ": render-geometry-motif

#let render-title-decoration(content, style) = {
  if style.title-decoration-mode == "none" {
    content
  } else if style.title-decoration-mode == "overline_label" {
    [#text(size: 7pt, weight: "bold", fill: style.accent, [PROJECT REPORT]) #v(2mm) #content]
  } else if style.title-decoration-mode == "underline_rule" {
    [#content #v(3mm) #line(length: 22mm, stroke: 0.7pt + style.accent)]
  } else if style.title-decoration-mode == "left_rule" {
    block(width: 100%, inset: (left: 4mm), stroke: (left: 1.5pt + style.accent), content)
  } else if style.title-decoration-mode == "corner_brackets" {
    block(width: 100%, inset: 3mm, stroke: (top: 0.5pt + style.accent, left: 0.5pt + style.accent), content)
  } else if style.title-decoration-mode == "boxed_eyebrow" {
    [#box(stroke: 0.5pt + style.accent, inset: (x: 2mm, y: 1mm), text(size: 7pt, fill: style.accent, [BRIEF])) #v(2mm) #content]
  } else if style.title-decoration-mode == "micro_kicker" {
    [#text(size: 6.5pt, tracking: 0.08em, fill: style.accent, [PROJECT / REPORT]) #v(2mm) #content]
  } else if style.title-decoration-mode == "accent_chip" {
    [#box(fill: style.accent, radius: 1mm, inset: (x: 2mm, y: 0.8mm), text(size: 6.5pt, fill: white, [REPORT])) #v(2mm) #content]
  } else if style.title-decoration-mode == "restrained_geometry" {
    render-geometry-motif(style.restrained-geometry-motif, style.restrained-geometry-placement, style, host: content)
  } else {
    panic("unknown title decoration mode: " + style.title-decoration-mode)
  }
}
