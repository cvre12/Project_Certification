// Base body flow only. Advanced report components belong to later tasks.
#let body-flow(style, body) = {
  if style.body-column-mode == "single_column" {
    body
  } else if style.body-column-mode == "double_column" {
    columns(2, gutter: 8mm, body)
  } else {
    panic("unsupported body-column-mode: " + style.body-column-mode)
  }
}
