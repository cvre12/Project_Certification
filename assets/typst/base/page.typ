// A4 page configuration. Invoke inside the document show rule.
#let configure-page(style) = body => {
  set page(
    paper: "a4",
    margin: (
      left: style.page-side-margin,
      right: style.page-side-margin,
      top: 14mm,
      bottom: 14mm,
    ),
    numbering: "1",
  )
  body
}
