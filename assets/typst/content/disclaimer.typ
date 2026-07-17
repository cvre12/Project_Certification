#let _disclaimer-copy(personality) = {
  if personality == "academic_journal" {
    [
      This report has been prepared for academic and project documentation purposes only. The analysis, findings, and conclusions are derived from the project materials and evidence approved for this report.

      Reasonable efforts have been made to preserve accuracy and completeness. No express or implied representation is made regarding suitability for any specific external purpose.

      The views expressed in this report remain limited to the project work presented here and do not necessarily represent the official position of any affiliated institution, advisor, partner, interviewee, or stakeholder.

      Readers remain responsible for independent interpretation and use of the material.
    ]
  } else if personality == "technical_whitepaper" or personality == "engineering_dossier" {
    [
      This report is provided for technical documentation, evaluation, and reference purposes only. The information and conclusions presented here are limited to the approved project evidence and implementation scope.

      Although reasonable care has been taken to preserve accuracy and clarity, no warranty is made regarding completeness, suitability, or external applicability beyond the documented scope.

      Independent technical review remains necessary before operational, commercial, or regulatory reliance.
    ]
  } else if personality == "consulting_report" or personality == "premium_proposal" {
    [
      This report has been prepared solely for project analysis, discussion, and internal decision support. It should not be interpreted as legal, financial, investment, regulatory, or commercial advice.

      The analysis and recommendations presented here depend on the evidence boundary and assumptions documented within the report. No representation or warranty is made regarding completeness or fitness for any separate decision context.

      Any action taken in reliance on this report remains the responsibility of the relevant decision-maker.
    ]
  } else if personality == "brochure_report" or personality == "saas_documentation" {
    [
      This report is intended for project presentation, documentation, and internal reference. The content reflects the approved project materials available at the time of report assembly.

      No guarantee is made regarding completeness, continuing validity, or suitability for external operational, contractual, or investment use.

      Independent review remains necessary before reliance in any formal decision setting.
    ]
  } else {
    [
      This report is intended solely for project documentation, academic discussion, and internal reference. The findings and interpretations presented here are limited to the approved project evidence.

      Reasonable efforts have been made to preserve accuracy and completeness. No guarantee is made regarding external applicability, completeness, or suitability for any separate purpose.

      The views expressed in this report do not necessarily reflect the official position of any affiliated institution, advisor, partner, or stakeholder.
    ]
  }
}

#let render-disclaimer(personality, style) = {
  set align(center)
  v(24mm)
  text(size: 16pt, weight: "bold", fill: style.primary, "Disclaimer")
  v(8mm)
  line(length: 28mm, stroke: 0.7pt + style.accent)
  v(12mm)
  align(left, block(
    width: 100%,
    fill: style.neutral-bg,
    inset: (x: 8mm, y: 8mm),
    stroke: 0.5pt + style.secondary,
    [
      #set text(size: 9.3pt, fill: style.title-fg)
      #set par(leading: 0.72em)
      #_disclaimer-copy(personality)
    ],
  ))
}
