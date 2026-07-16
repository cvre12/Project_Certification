// Minimal document color configuration; component palettes are added later.
#let configure-colors(style) = body => {
  set page(fill: style.neutral-bg)
  set text(fill: style.primary)
  body
}
