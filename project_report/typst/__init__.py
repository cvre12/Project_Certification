"""Safe Python-to-Typst serialization helpers."""

from project_report.typst.escape import typst_text
from project_report.typst.serialize import serialize_style

__all__ = ["serialize_style", "typst_text"]
