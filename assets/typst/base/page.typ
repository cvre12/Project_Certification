// A4 page configuration. Invoke inside the document show rule.
#let configure-page(style) = body => {
  let page-numbering = if style.page-number-mode == "none" {
    none
  } else {
    "1"
  }
  let page-number-align = if style.page-number-mode == "bottom_right" {
    bottom + right
  } else {
    bottom + center
  }
  set page(
    paper: "a4",
    margin: (
      left: style.page-side-margin,
      right: style.page-side-margin,
      top: 14mm,
      bottom: 14mm,
    ),
    numbering: page-numbering,
    number-align: page-number-align,
  )
  body
}
