#let _items(items, marker) = {
  for item in items {
    grid(columns: (auto, 1fr), gutter: 2.5mm, marker, item)
    v(1.2mm)
  }
}

#let render-list(items, style) = {
  if style.list-treatment == "classic_bullets" {
    block(above: 2mm, below: 4mm, inset: (left: 3mm), _items(items, sym.bullet))
  } else if style.list-treatment == "square_bullets" {
    block(above: 2mm, below: 4mm, inset: (left: 3mm), _items(items, rect(width: 1.5mm, height: 1.5mm, fill: style.primary)))
  } else if style.list-treatment == "numbered_steps" {
    block(above: 2mm, below: 4mm, inset: (left: 3mm), {
      for (index, item) in items.enumerate() {
        grid(columns: (auto, 1fr), gutter: 2.5mm, box(fill: style.primary, inset: 1mm, text(size: 7pt, fill: white, str(index + 1))), item)
        v(1.2mm)
      }
    })
  } else if style.list-treatment == "dash_lists" {
    block(above: 2mm, below: 4mm, inset: (left: 3mm), _items(items, [–]))
  } else if style.list-treatment == "accent_markers" {
    block(above: 2mm, below: 4mm, inset: (left: 3mm), _items(items, text(fill: style.accent, weight: "bold", [›])))
  } else {
    panic("unknown list treatment: " + style.list-treatment)
  }
}
