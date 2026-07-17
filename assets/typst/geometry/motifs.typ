#let _hline(color, width: 15mm, weight: 0.7pt) = line(length: width, stroke: weight + color)
#let _vline(color, height: 7mm, weight: 0.7pt) = line(start: (0pt, 0pt), end: (0pt, height), stroke: weight + color)
#let _dot(color, size: 1.6mm) = circle(radius: size / 2, fill: color)
#let _square(color, size: 3mm, outlined: false) = if outlined { rect(width: size, height: size, stroke: 0.7pt + color) } else { rect(width: size, height: size, fill: color) }
#let _l(color, horizontal: 8mm, vertical: 5mm, flip-h: false, flip-v: false) = {
  let corner = grid(columns: (auto,), rows: (auto, auto), row-gutter: 0pt, _hline(color, width: horizontal), align(if flip-h { right } else { left }, _vline(color, height: vertical)))
  if flip-v { rotate(180deg, corner) } else if flip-h { rotate(180deg, corner) } else { corner }
}

#let _motif(motif, style) = {
  let color = style.accent
  if motif == "hairline" {
    _hline(color)
  } else if motif == "double-line" {
    grid(rows: (auto, auto), row-gutter: 1.2mm, _hline(color, width: 15mm), _hline(color, width: 15mm))
  } else if motif == "asym-line" {
    grid(rows: (auto, auto), row-gutter: 1.2mm, _hline(color, width: 17mm), _hline(color, width: 9mm))
  } else if motif == "vertical" {
    _vline(color)
  } else if motif == "dual-vertical" {
    grid(columns: (auto, auto), gutter: 1.4mm, _vline(color), _vline(color))
  } else if motif == "underline" {
    _hline(color, width: 20mm, weight: 1pt)
  } else if motif == "overline" {
    _hline(color, width: 12mm, weight: 0.5pt)
  } else if motif == "l-tl" {
    _l(color)
  } else if motif == "l-tr" {
    _l(color, flip-h: true)
  } else if motif == "l-bl" {
    _l(color, flip-v: true)
  } else if motif == "l-br" {
    rotate(180deg, _l(color))
  } else if motif == "l-diag-a" {
    grid(columns: (auto, 1fr, auto), _l(color), [], rotate(180deg, _l(color)))
  } else if motif == "l-diag-b" {
    grid(columns: (auto, 1fr, auto), rotate(90deg, _l(color)), [], rotate(270deg, _l(color)))
  } else if motif == "four-corners" {
    grid(columns: (auto, 1fr, auto), rows: (auto, auto), row-gutter: 3mm, _l(color), [], rotate(90deg, _l(color)), rotate(270deg, _l(color)), [], rotate(180deg, _l(color)))
  } else if motif == "crop-marks" {
    grid(columns: (auto, 1fr, auto), rows: (auto, auto), row-gutter: 4mm, _l(color, horizontal: 4mm, vertical: 3mm), [], rotate(90deg, _l(color, horizontal: 4mm, vertical: 3mm)), rotate(270deg, _l(color, horizontal: 4mm, vertical: 3mm)), [], rotate(180deg, _l(color, horizontal: 4mm, vertical: 3mm)))
  } else if motif == "stepped-l" {
    grid(columns: (auto, auto), gutter: 1.2mm, _l(color), _l(color, horizontal: 5mm, vertical: 3mm))
  } else if motif == "double-l" {
    grid(columns: (auto, auto), gutter: 1.2mm, _l(color), _l(color))
  } else if motif == "long-l-h" {
    _l(color, horizontal: 20mm, vertical: 4mm)
  } else if motif == "long-l-v" {
    _l(color, horizontal: 5mm, vertical: 12mm)
  } else if motif == "top-pair-l" {
    grid(columns: (auto, 1fr, auto), _l(color), [], rotate(90deg, _l(color)))
  } else if motif == "bottom-pair-l" {
    grid(columns: (auto, 1fr, auto), rotate(270deg, _l(color)), [], rotate(180deg, _l(color)))
  } else if motif == "left-pair-l" {
    grid(rows: (auto, auto), row-gutter: 3mm, _l(color), rotate(270deg, _l(color)))
  } else if motif == "offset-pair-l" {
    grid(columns: (auto, auto), gutter: 2mm, _l(color, horizontal: 9mm), _l(color, horizontal: 5mm, vertical: 3mm))
  } else if motif == "single-dot" {
    _dot(color)
  } else if motif == "dot-row" {
    grid(columns: (auto, auto, auto), gutter: 2mm, _dot(color), _dot(color), _dot(color))
  } else if motif == "solid-bar" {
    rect(width: 14mm, height: 2mm, fill: color)
  } else if motif == "outline-rect" {
    rect(width: 13mm, height: 4mm, stroke: 0.7pt + color)
  } else if motif == "offset-rects" {
    grid(columns: (auto, auto), gutter: 1.5mm, rect(width: 8mm, height: 4mm, stroke: 0.7pt + color), rect(width: 6mm, height: 3mm, stroke: 0.7pt + color))
  } else if motif == "triangle-cut" {
    polygon((0mm, 0mm), (5mm, 0mm), (0mm, 5mm), fill: color)
  } else if motif == "triangle-pointer" {
    polygon((0mm, 0mm), (6mm, 3mm), (0mm, 6mm), fill: color)
  } else if motif == "diamond" {
    rotate(45deg, _square(color, size: 3mm))
  } else if motif == "solid-square" {
    _square(color)
  } else if motif == "outline-square" {
    _square(color, outlined: true)
  } else if motif == "paired-squares" {
    grid(columns: (auto, auto), gutter: 1.8mm, _square(color, size: 2.8mm), _square(color, size: 2.8mm, outlined: true))
  } else if motif == "line-dot" {
    grid(columns: (auto, auto), gutter: 2mm, _hline(color, width: 12mm), _dot(color))
  } else if motif == "l-dot" {
    grid(columns: (auto, auto), gutter: 2mm, _l(color), _dot(color))
  } else if motif == "l-line" {
    grid(columns: (auto, auto), gutter: 2mm, _l(color), _hline(color, width: 10mm))
  } else if motif == "ring-line" {
    grid(columns: (auto, auto), gutter: 2mm, circle(radius: 1.5mm, stroke: 0.7pt + color), _hline(color, width: 11mm))
  } else if motif == "spine-ticks" {
    grid(columns: (auto, auto), gutter: 1.5mm, _vline(color, height: 10mm), grid(rows: (auto, auto, auto), row-gutter: 1.4mm, _hline(color, width: 4mm), _hline(color, width: 4mm), _hline(color, width: 4mm)))
  } else if motif == "top-segment" {
    grid(columns: (auto, auto), gutter: 1.5mm, rect(width: 5mm, height: 1.5mm, fill: color), _hline(color, width: 12mm))
  } else if motif == "tri-line" {
    grid(rows: (auto, auto, auto), row-gutter: 1mm, _hline(color, width: 16mm), _hline(color, width: 11mm), _hline(color, width: 6mm))
  } else {
    panic("unknown restrained geometry motif: " + motif)
  }
}

#let _placement-valid(motif, placement) = {
  if motif == "hairline" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "double-line" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "asym-line" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "vertical" { placement == "title_side_start" or placement == "title_side_end" }
  else if motif == "dual-vertical" { placement == "title_side_start" or placement == "title_side_end" }
  else if motif == "underline" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "overline" { placement == "above_title_start" or placement == "above_title_center" or placement == "above_title_end" }
  else if motif == "l-tl" { placement == "title_top_start_corner" or placement == "above_title_start" }
  else if motif == "l-tr" { placement == "title_top_end_corner" or placement == "above_title_end" }
  else if motif == "l-bl" { placement == "title_bottom_start_corner" or placement == "below_title_start" }
  else if motif == "l-br" { placement == "title_bottom_end_corner" or placement == "below_title_end" }
  else if motif == "l-diag-a" { placement == "title_diagonal_start_end" }
  else if motif == "l-diag-b" { placement == "title_diagonal_end_start" }
  else if motif == "four-corners" { placement == "title_four_corners" }
  else if motif == "crop-marks" { placement == "title_four_outer_corners" }
  else if motif == "stepped-l" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "double-l" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "long-l-h" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "long-l-v" { placement == "title_side_start" or placement == "title_side_end" }
  else if motif == "top-pair-l" { placement == "title_top_pair" }
  else if motif == "bottom-pair-l" { placement == "title_bottom_pair" }
  else if motif == "left-pair-l" { placement == "title_side_start_pair" }
  else if motif == "offset-pair-l" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "single-dot" { placement == "above_title_start" or placement == "above_title_end" or placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "dot-row" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "solid-bar" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "outline-rect" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "offset-rects" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "triangle-cut" { placement == "title_top_start_corner" or placement == "title_top_end_corner" }
  else if motif == "triangle-pointer" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "diamond" { placement == "above_title_center" or placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "solid-square" { placement == "above_title_start" or placement == "above_title_end" or placement == "below_title_start" or placement == "below_title_end" }
  else if motif == "outline-square" { placement == "above_title_start" or placement == "above_title_end" or placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "paired-squares" { placement == "above_title_start" or placement == "above_title_end" or placement == "below_title_start" or placement == "below_title_end" }
  else if motif == "line-dot" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "l-dot" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "l-line" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "ring-line" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else if motif == "spine-ticks" { placement == "title_side_start" or placement == "title_side_end" }
  else if motif == "top-segment" { placement == "above_title_start" or placement == "above_title_center" or placement == "above_title_end" }
  else if motif == "tri-line" { placement == "below_title_start" or placement == "below_title_center" or placement == "below_title_end" }
  else { panic("unknown restrained geometry motif: " + motif) }
}

#let _place(placement, ornament, host) = {
  let has-host = host != none
  if placement == "above_title_start" {
    [#align(left, ornament) #if has-host { v(3mm); host }]
  } else if placement == "above_title_center" {
    [#align(center, ornament) #if has-host { v(3mm); host }]
  } else if placement == "above_title_end" {
    [#align(right, ornament) #if has-host { v(3mm); host }]
  } else if placement == "below_title_start" {
    [#if has-host { host; v(3mm) } #align(left, ornament)]
  } else if placement == "below_title_center" {
    [#if has-host { host; v(3mm) } #align(center, ornament)]
  } else if placement == "below_title_end" {
    [#if has-host { host; v(3mm) } #align(right, ornament)]
  } else if placement == "title_side_start" {
    if has-host { grid(columns: (auto, 1fr), gutter: 4mm, align(center + horizon, ornament), host) } else { align(left, ornament) }
  } else if placement == "title_side_end" {
    if has-host { grid(columns: (1fr, auto), gutter: 4mm, host, align(center + horizon, ornament)) } else { align(right, ornament) }
  } else if placement == "title_top_start_corner" {
    [#align(left, ornament) #if has-host { v(2mm); host }]
  } else if placement == "title_top_end_corner" {
    [#align(right, ornament) #if has-host { v(2mm); host }]
  } else if placement == "title_bottom_start_corner" {
    [#if has-host { host; v(2mm) } #align(left, ornament)]
  } else if placement == "title_bottom_end_corner" {
    [#if has-host { host; v(2mm) } #align(right, ornament)]
  } else if placement == "title_top_pair" {
    [#align(center, ornament) #if has-host { v(2mm); host }]
  } else if placement == "title_bottom_pair" {
    [#if has-host { host; v(2mm) } #align(center, ornament)]
  } else if placement == "title_side_start_pair" {
    if has-host { grid(columns: (auto, 1fr), gutter: 4mm, align(center + horizon, ornament), host) } else { align(left, ornament) }
  } else if placement == "title_diagonal_start_end" {
    [#align(center, ornament) #if has-host { v(2mm); host }]
  } else if placement == "title_diagonal_end_start" {
    [#align(center, ornament) #if has-host { v(2mm); host }]
  } else if placement == "title_four_corners" {
    [#align(center, ornament) #if has-host { v(2mm); host }]
  } else if placement == "title_four_outer_corners" {
    [#align(center, ornament) #if has-host { v(2mm); host }]
  } else {
    panic("unknown restrained geometry placement: " + placement)
  }
}

#let render-geometry-motif(motif, placement, style, host: none) = {
  if not _placement-valid(motif, placement) {
    panic("invalid restrained geometry placement " + placement + " for motif " + motif)
  }
  block(width: 100%, above: 1mm, below: 1mm, _place(placement, _motif(motif, style), host))
}
