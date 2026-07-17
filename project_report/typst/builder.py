from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from project_report.report.models import ReportIR
from project_report.style.models import StyleSpec
from project_report.typst.escape import _typst_string
from project_report.typst.serialize import serialize_style
from project_report.typst.task_copy import copy_task_typst_assets


def _typst_key(name: str) -> str:
    return name.replace("_", "-")


def _serialize_document_value(value: object, *, indent: int = 0) -> str:
    if value is None:
        return "none"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return _typst_string(value)
    if isinstance(value, Mapping):
        padding = " " * indent
        child_padding = " " * (indent + 2)
        fields = [
            f"{child_padding}{_typst_key(str(key))}: "
            f"{_serialize_document_value(item, indent=indent + 2)},"
            for key, item in value.items()
        ]
        return "(\n" + "\n".join(fields) + f"\n{padding})"
    if isinstance(value, list | tuple):
        items = [
            _serialize_document_value(item, indent=indent + 2)
            for item in value
        ]
        if not items:
            return "()"
        suffix = "," if len(items) == 1 else ""
        return "(" + ", ".join(items) + suffix + ")"
    raise TypeError(f"Unsupported ReportIR value type: {type(value).__name__}")


def serialize_document(report: ReportIR) -> str:
    """Serialize frozen report content as inert Typst data."""

    if not isinstance(report, ReportIR):
        raise TypeError("serialize_document requires a ReportIR")
    payload = report.model_dump(mode="python")
    return "\n".join(
        (
            "// Generated report data only. "
            "User text cannot create Typst code or paths.",
            f"#let project-document = {_serialize_document_value(payload)}",
            "",
        )
    )


def _report_source(skeleton: str) -> str:
    return "\n".join(
        (
            '#import "base/page.typ": configure-page',
            '#import "base/typography.typ": configure-typography',
            '#import "base/colors.typ": configure-colors',
            '#import "style.typ": project-style',
            '#import "document.typ": project-document',
            f'#import "skeletons/{skeleton}.typ": render-report',
            "",
            "#show: configure-page(project-style)",
            "#show: configure-typography(project-style)",
            "#show: configure-colors(project-style)",
            "",
            "#render-report(project-document, project-style)",
            "",
        )
    )


def build_typst(report: ReportIR, style: StyleSpec, run_dir: Path) -> Path:
    """Build a closed, task-local ``report.typ`` source tree.

    This function creates source only. Compilation and repair belong to the
    following workflow boundary and are intentionally not performed here.
    """

    if not isinstance(report, ReportIR):
        raise TypeError("build_typst requires a ReportIR")
    if not isinstance(style, StyleSpec):
        raise TypeError("build_typst requires a StyleSpec")

    typst_dir = Path(run_dir) / "typst"
    copy_task_typst_assets(style.skeleton, typst_dir)
    (typst_dir / "style.typ").write_text(
        serialize_style(style), encoding="utf-8"
    )
    (typst_dir / "document.typ").write_text(
        serialize_document(report), encoding="utf-8"
    )
    report_path = typst_dir / "report.typ"
    report_path.write_text(_report_source(style.skeleton), encoding="utf-8")
    return report_path


__all__ = ["build_typst", "serialize_document"]
