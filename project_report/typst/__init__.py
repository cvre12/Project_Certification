"""Safe Python-to-Typst serialization and report-building helpers."""

from project_report.typst.builder import build_typst
from project_report.typst.compiler import CompileAttempt, compile_typst
from project_report.typst.diagnostics import TypstDiagnostic, parse_typst_diagnostics
from project_report.typst.escape import typst_text
from project_report.typst.repair import (
    CompileRepairContext,
    RepairHypothesis,
    repair_compile_failure,
)
from project_report.typst.serialize import serialize_style

__all__ = [
    "CompileAttempt",
    "CompileRepairContext",
    "RepairHypothesis",
    "TypstDiagnostic",
    "build_typst",
    "compile_typst",
    "parse_typst_diagnostics",
    "repair_compile_failure",
    "serialize_style",
    "typst_text",
]
