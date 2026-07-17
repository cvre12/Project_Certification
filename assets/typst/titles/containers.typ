#let render-title-container(content, style) = {
  if style.title-container-mode == "none" {
    content
  } else if style.title-container-mode == "embedded_card" {
    block(width: 100%, fill: white, stroke: 0.5pt + style.secondary, radius: 1.5mm, inset: 5mm, content)
  } else if style.title-container-mode == "inset_panel" {
    block(width: 94%, fill: style.neutral-bg, inset: 5mm, content)
  } else if style.title-container-mode == "summary_attached" {
    block(width: 100%, stroke: (bottom: 1.5pt + style.accent), inset: (bottom: 4mm), content)
  } else {
    panic("unknown title container mode: " + style.title-container-mode)
  }
}
