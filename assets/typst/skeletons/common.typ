#import "../base/flow.typ": body-flow
#import "../covers/layouts.typ": cover-layout-is-compact, render-cover
#import "../sections/openings.typ": render-section-opening
#import "../sections/shells.typ": render-section-shell
#import "../sections/dividers.typ": render-divider
#import "../content/lists.typ": render-list
#import "../content/disclaimer.typ": render-disclaimer
#import "../content/summaries.typ": render-summary
#import "../content/tables.typ": render-table
#import "../content/team-section.typ": render-team-section

#let _paragraph-content(paragraphs) = {
  for paragraph in paragraphs {
    par(paragraph)
    v(2mm)
  }
}

#let _ordinary-flow(section, extra-items, style) = {
  let body = {
    _paragraph-content(section.paragraphs)
    if section.numbered-items.len() > 0 {
      render-list(section.numbered-items, style)
    }
    if extra-items.len() > 0 {
      render-list(extra-items, style)
    }
  }
  body-flow(style, body)
}

#let _render-wide-table(table-data, style) = {
  if table-data != none {
    render-section-shell(render-table(table-data.headers, table-data.rows, style), style)
  }
}

#let _render-section(number, section, extra-items, style) = {
  render-section-opening(number, section.section-title, style)
  render-section-shell(_ordinary-flow(section, extra-items, style), style)
  _render-wide-table(section.table, style)
}

#let _render-summary(section, root-title, style) = {
  render-section-opening("01", section.section-title, style)
  let summary-body = {
    if section.document-title != root-title {
      strong(section.document-title)
      v(2mm)
    }
    _paragraph-content(section.paragraphs)
  }
  render-summary(summary-body, style)
}

#let _rhythm-gap(style) = {
  if style.spacing-rhythm == "dense" { 2mm }
  else if style.spacing-rhythm == "balanced" { 4mm }
  else if style.spacing-rhythm == "airy" { 6mm }
  else if style.spacing-rhythm == "luxurious" { 9mm }
  else { panic("unknown spacing rhythm: " + style.spacing-rhythm) }
}

#let _typography-size(style) = {
  if style.typography-mode == "serif_formal" { 10pt }
  else if style.typography-mode == "sans_clean" { 9.8pt }
  else if style.typography-mode == "editorial_mix" { 10.2pt }
  else if style.typography-mode == "docs_ui" { 9.4pt }
  else if style.typography-mode == "proposal_luxury" { 10.4pt }
  else { panic("unknown typography mode: " + style.typography-mode) }
}

#let _architecture-label(personality) = {
  if personality == "academic_journal" { "RESEARCH REPORT" }
  else if personality == "technical_whitepaper" { "TECHNICAL WHITEPAPER" }
  else if personality == "consulting_report" { "ADVISORY REPORT" }
  else if personality == "editorial_feature" { "FEATURE REPORT" }
  else if personality == "saas_documentation" { "SYSTEM DOCUMENTATION" }
  else if personality == "premium_proposal" { "PROJECT PROPOSAL" }
  else if personality == "annual_report" { "ANNUAL REVIEW" }
  else if personality == "strategy_memo" { "STRATEGY MEMO" }
  else if personality == "engineering_dossier" { "ENGINEERING DOSSIER" }
  else if personality == "brochure_report" { "PROJECT BRIEF" }
  else { panic("unknown report personality: " + personality) }
}

#let _architecture-boundary(personality, label, style) = {
  render-divider(label, style)
  if personality == "annual_report" {
    pagebreak(weak: true)
  } else if personality == "engineering_dossier" and label == "Solution" {
    pagebreak(weak: true)
  } else if personality == "editorial_feature" {
    v(_rhythm-gap(style))
  } else if personality == "premium_proposal" {
    v(_rhythm-gap(style) * 1.5)
  } else if personality == "brochure_report" {
    v(_rhythm-gap(style) / 2)
  } else if personality == "technical_whitepaper" {
    v(2mm)
  } else if personality == "consulting_report" {
    v(1mm)
  } else if personality == "strategy_memo" {
    v(0.5mm)
  }
}

#let render-report-with-personality(document, style, personality) = {
  set text(size: _typography-size(style))
  set par(spacing: _rhythm-gap(style))

  let label = _architecture-label(personality)
  if style.disclaimer-mode == "first_page" {
    render-disclaimer(personality, style)
    pagebreak()
  }
  let cover-meta = {
    label
    h(2mm)
    document.team.organization
    if style.subtitle-mode == "none" and document.subtitle != none {
      linebreak()
      document.subtitle
    }
  }
  if cover-layout-is-compact(style) {
    render-cover(document.document-title, document.subtitle, cover-meta, style)
  } else {
    render-cover(document.document-title, document.subtitle, cover-meta, style)
    pagebreak()
  }

  _render-summary(document.executive-summary, document.document-title, style)
  _architecture-boundary(personality, "Context", style)

  _render-section("02", document.background-goals, document.background-goals.goals, style)
  _architecture-boundary(personality, "Team", style)

  render-team-section("03", document.team, style)
  _architecture-boundary(personality, "Solution", style)

  _render-section("04", document.technical-solution, document.technical-solution.modules, style)
  _architecture-boundary(personality, "Outcomes", style)

  _render-section("05", document.outcomes, document.outcomes.outcomes, style)
  _architecture-boundary(personality, "Conclusion", style)

  render-section-opening("06", document.conclusion.section-title, style)
  render-section-shell(_ordinary-flow(document.conclusion, (), style), style)
}
