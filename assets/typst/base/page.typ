#let page-number-offset = state("page-number-offset", 0)

#let page-footer(style) = context {
  if style.page-number-mode == "none" {
    none
  } else {
    let current = counter(page).get().first()
    let offset = page-number-offset.get()
    let visible = current - offset
    if visible < 1 {
      none
    } else if style.page-number-mode == "bottom_right" {
      align(right, [#visible])
    } else {
      align(center, [#visible])
    }
  }
}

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
    numbering: none,
    footer: page-footer(style),
  )
  body
}
