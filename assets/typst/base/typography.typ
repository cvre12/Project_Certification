// The font family is selected and frozen in Python. Never choose a fallback.
#let configure-typography(style) = body => {
  set text(
    font: style.font-family,
    fallback: false,
    size: 10pt,
  )
  set par(leading: 0.65em)
  body
}
