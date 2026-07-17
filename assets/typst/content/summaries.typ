#let render-summary(summary, style) = {
  if style.summary-treatment == "none" {
    block(above: 3mm, below: 5mm, summary)
  } else if style.summary-treatment == "summary_strip" {
    block(above: 3mm, below: 5mm, width: 100%, fill: style.neutral-bg, inset: (x: 4mm, y: 2.5mm), stroke: (left: 1.5pt + style.accent), summary)
  } else if style.summary-treatment == "executive_box" {
    block(above: 3mm, below: 5mm, width: 100%, stroke: 0.6pt + style.secondary, inset: 4mm, [#text(size: 7pt, weight: "bold", fill: style.accent, [EXECUTIVE SUMMARY]) #v(2mm) #summary])
  } else if style.summary-treatment == "quote_pullout" {
    block(above: 4mm, below: 6mm, width: 88%, inset: (left: 5mm, y: 2mm), stroke: (left: 2pt + style.accent), text(size: 12pt, style: "italic", fill: style.primary, summary))
  } else if style.summary-treatment == "metric_band" {
    block(above: 3mm, below: 5mm, width: 100%, fill: style.primary, inset: 4mm, text(fill: white, weight: "medium", summary))
  } else if style.summary-treatment == "side_note" {
    block(above: 3mm, below: 5mm, width: 72%, inset: (left: 4mm, y: 2mm), stroke: (left: 0.8pt + style.accent), text(size: 9pt, fill: style.secondary, summary))
  } else {
    panic("unknown summary treatment: " + style.summary-treatment)
  }
}
