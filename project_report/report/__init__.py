"""Typed report content, generation, validation, and repair contracts."""

from project_report.report.assemble import assemble_report_ir, derive_conclusion_section
from project_report.report.models import (
    BackgroundGoalsSection,
    BaseSection,
    ConclusionSection,
    ExecutiveSummarySection,
    OutcomesSection,
    ReportIR,
    StructuredTable,
    TechnicalSolutionSection,
)

__all__ = [
    "BackgroundGoalsSection",
    "BaseSection",
    "ConclusionSection",
    "ExecutiveSummarySection",
    "OutcomesSection",
    "ReportIR",
    "StructuredTable",
    "TechnicalSolutionSection",
    "assemble_report_ir",
    "derive_conclusion_section",
]
