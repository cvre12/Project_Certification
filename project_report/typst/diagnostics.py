from __future__ import annotations

from dataclasses import dataclass
import re


_ANSI_ESCAPE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_HEADER = re.compile(r"(?m)^(error|warning):\s*(.+?)\s*$")
_LOCATION = re.compile(
    r"(?:┌─|╭─|-->?)\s*(.+?):(\d+):(\d+)\s*$", re.MULTILINE
)


@dataclass(frozen=True, slots=True)
class TypstDiagnostic:
    severity: str
    message: str
    file: str | None = None
    line: int | None = None
    column: int | None = None
    raw: str = ""


def parse_all_typst_diagnostics(stderr: str) -> tuple[TypstDiagnostic, ...]:
    """Parse every ordered Typst error/warning block retained in stderr."""

    clean = _ANSI_ESCAPE.sub("", stderr or "")
    headers = tuple(_HEADER.finditer(clean))
    diagnostics: list[TypstDiagnostic] = []
    for index, header in enumerate(headers):
        end = headers[index + 1].start() if index + 1 < len(headers) else len(clean)
        raw = clean[header.start():end].rstrip()
        location = _LOCATION.search(raw)
        diagnostics.append(
            TypstDiagnostic(
                severity=header.group(1),
                message=header.group(2).strip(),
                file=location.group(1).strip() if location else None,
                line=int(location.group(2)) if location else None,
                column=int(location.group(3)) if location else None,
                raw=raw,
            )
        )
    return tuple(diagnostics)


def parse_typst_diagnostics(stderr: str) -> TypstDiagnostic:
    """Return the first parsed diagnostic for the planned compatibility API."""

    diagnostics = parse_all_typst_diagnostics(stderr)
    if diagnostics:
        return diagnostics[0]
    return TypstDiagnostic(
        severity="error",
        message=(stderr or "Typst compilation failed without a diagnostic").strip(),
        raw=stderr or "",
    )


__all__ = [
    "TypstDiagnostic",
    "parse_all_typst_diagnostics",
    "parse_typst_diagnostics",
]
