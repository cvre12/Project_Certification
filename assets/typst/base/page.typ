#let compact-cover-layout(style) = {
  let layout = style.cover-layout
  layout == "journal_cover" or layout == "split_cover" or layout == "asym_cover" or layout == "narrow_column_cover"
}

#let page-footer(style) = context {
  if style.page-number-mode == "none" {
    none
  } else {
    let current = counter(page).get().first()
    let hidden = (if style.disclaimer-mode == "first_page" { 1 } else { 0 }) + (if compact-cover-layout(style) { 0 } else { 1 })
    let visible = current - hidden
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
