#let _subtitle-line(subtitle, style, label: none, italic: false) = {
  let content = if label == none { subtitle } else { [#text(weight: "bold", label) #h(2mm) #subtitle] }
  text(size: 9pt, fill: style.secondary, style: if italic { "italic" } else { "normal" }, content)
}

#let render-subtitle(subtitle, style) = {
  if style.subtitle-mode == "none" {
    none
  } else if style.subtitle-mode == "short_descriptor" {
    _subtitle-line(subtitle, style)
  } else if style.subtitle-mode == "two_part_descriptor" {
    _subtitle-line(subtitle, style, label: "SCOPE")
  } else if style.subtitle-mode == "thin_kicker_line" {
    [#line(length: 12mm, stroke: 0.5pt + style.accent) #h(2mm) #_subtitle-line(subtitle, style)]
  } else if style.subtitle-mode == "institutional_subtitle" {
    _subtitle-line(subtitle, style, label: "INSTITUTION")
  } else if style.subtitle-mode == "concise_scope_line" {
    _subtitle-line(subtitle, style, label: "SCOPE")
  } else if style.subtitle-mode == "industry_scope_line" {
    _subtitle-line(subtitle, style, label: "INDUSTRY")
  } else if style.subtitle-mode == "region_context_line" {
    _subtitle-line(subtitle, style, label: "REGION")
  } else if style.subtitle-mode == "issue_focus_line" {
    _subtitle-line(subtitle, style, label: "FOCUS")
  } else if style.subtitle-mode == "value_statement" {
    _subtitle-line(subtitle, style, italic: true)
  } else if style.subtitle-mode == "methodology_line" {
    _subtitle-line(subtitle, style, label: "METHOD")
  } else if style.subtitle-mode == "time_horizon_line" {
    _subtitle-line(subtitle, style, label: "HORIZON")
  } else if style.subtitle-mode == "audience_line" {
    _subtitle-line(subtitle, style, label: "AUDIENCE")
  } else if style.subtitle-mode == "document_type_line" {
    _subtitle-line(subtitle, style, label: "DOCUMENT")
  } else if style.subtitle-mode == "status_line" {
    _subtitle-line(subtitle, style, label: "STATUS")
  } else if style.subtitle-mode == "compliance_line" {
    _subtitle-line(subtitle, style, label: "COMPLIANCE")
  } else if style.subtitle-mode == "contrast_subline" {
    text(size: 9pt, weight: "bold", fill: style.accent, subtitle)
  } else if style.subtitle-mode == "numeric_signal_line" {
    _subtitle-line(subtitle, style, label: "01")
  } else if style.subtitle-mode == "outcome_hint_line" {
    _subtitle-line(subtitle, style, label: "OUTCOME")
  } else if style.subtitle-mode == "minimalist_meta_line" {
    text(size: 8pt, fill: style.secondary, subtitle)
  } else if style.subtitle-mode == "dual_phrase_line" {
    _subtitle-line(subtitle, style, label: "A / B")
  } else if style.subtitle-mode == "question_subline" {
    _subtitle-line(subtitle, style, label: "QUESTION")
  } else if style.subtitle-mode == "action_subline" {
    _subtitle-line(subtitle, style, label: "ACTION")
  } else if style.subtitle-mode == "scenario_subline" {
    _subtitle-line(subtitle, style, label: "SCENARIO")
  } else if style.subtitle-mode == "strategic_subline" {
    _subtitle-line(subtitle, style, label: "STRATEGY")
  } else if style.subtitle-mode == "technical_depth_line" {
    _subtitle-line(subtitle, style, label: "TECHNICAL")
  } else if style.subtitle-mode == "business_bridge_line" {
    _subtitle-line(subtitle, style, label: "BUSINESS")
  } else if style.subtitle-mode == "risk_focus_line" {
    _subtitle-line(subtitle, style, label: "RISK")
  } else if style.subtitle-mode == "capability_line" {
    _subtitle-line(subtitle, style, label: "CAPABILITY")
  } else if style.subtitle-mode == "programmatic_line" {
    _subtitle-line(subtitle, style, label: "PROGRAM")
  } else if style.subtitle-mode == "evidence_line" {
    _subtitle-line(subtitle, style, label: "EVIDENCE")
  } else if style.subtitle-mode == "design_intent_line" {
    _subtitle-line(subtitle, style, label: "DESIGN")
  } else {
    panic("unknown subtitle mode: " + style.subtitle-mode)
  }
}
