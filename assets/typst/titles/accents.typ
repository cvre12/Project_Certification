#let render-title-accent(title, subtitle, style) = {
  if style.title-accent-mode == "none" {
    (title: title, subtitle: subtitle, before: none, after: none)
  } else if style.title-accent-mode == "accent_word" {
    (title: text(fill: style.accent, title), subtitle: subtitle, before: none, after: none)
  } else if style.title-accent-mode == "kicker_accent" {
    (title: title, subtitle: subtitle, before: text(size: 7pt, weight: "bold", fill: style.accent, [PROJECT BRIEF]), after: none)
  } else if style.title-accent-mode == "divider_accent" {
    (title: title, subtitle: subtitle, before: none, after: line(length: 14mm, stroke: 1pt + style.accent))
  } else if style.title-accent-mode == "subtitle_accent" {
    (title: title, subtitle: text(fill: style.accent, subtitle), before: none, after: none)
  } else if style.title-accent-mode == "border_accent" {
    (title: title, subtitle: subtitle, before: rect(width: 8mm, height: 1.5mm, fill: style.accent), after: none)
  } else {
    panic("unknown title accent mode: " + style.title-accent-mode)
  }
}
