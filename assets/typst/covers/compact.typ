#import "../titles/title-systems.typ": render-document-title

#let _compact-meta(rank, organization, style) = {
  [
    #text(size: 8.5pt, weight: "bold", fill: style.accent, rank)
    #v(1.2mm)
    #text(size: 8pt, fill: style.secondary, organization)
  ]
}

#let _compact-align(content, style) = {
  if style.title-alignment-mode == "centered" {
    align(center, content)
  } else if style.title-alignment-mode == "left" {
    align(left, content)
  } else if style.title-alignment-mode == "split" {
    grid(columns: (3fr, 1fr), gutter: 6mm, content, [])
  } else if style.title-alignment-mode == "offset_left" {
    block(width: 100%, inset: (left: 8mm), content)
  } else if style.title-alignment-mode == "narrow_column" {
    block(width: 100%, inset: (right: 22mm), content)
  } else {
    panic("unknown title alignment mode: " + style.title-alignment-mode)
  }
}

#let render-compact-cover(title, organization, rank, style) = {
  block(
    width: 100%,
    height: 64mm,
    breakable: false,
    below: 4mm,
    [
      #render-document-title(title, none, style)
      #v(1mm)
      #_compact-align(_compact-meta(rank, organization, style), style)
    ],
  )
}
