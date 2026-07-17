#let render-title-surface(content, style) = {
  if style.title-surface-mode == "plain" {
    block(width: 100%, content)
  } else if style.title-surface-mode == "soft_tint" {
    block(width: 100%, fill: style.neutral-bg, inset: 5mm, content)
  } else if style.title-surface-mode == "solid_band" {
    block(width: 100%, fill: style.primary, inset: 5mm, text(fill: style.title-fg, content))
  } else if style.title-surface-mode == "framed_panel" {
    block(width: 100%, stroke: 0.7pt + style.secondary, inset: 5mm, content)
  } else if style.title-surface-mode == "tinted_card" {
    block(width: 100%, fill: style.neutral-bg, radius: 2mm, inset: 5mm, content)
  } else if style.title-surface-mode == "high_contrast_block" {
    block(width: 100%, fill: style.primary, inset: 6mm, text(fill: white, content))
  } else {
    panic("unknown title surface mode: " + style.title-surface-mode)
  }
}
