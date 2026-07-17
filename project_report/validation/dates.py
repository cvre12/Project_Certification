from __future__ import annotations

import re
from typing import Final

from pydantic import BaseModel, ConfigDict, Field


class ForbiddenDateMatch(BaseModel):
    """One stable, source-positioned temporal-policy match."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    text: str
    start: int = Field(ge=0)
    end: int = Field(ge=0)


_MONTH: Final[str] = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?)"
)
_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    (
        "month_year",
        re.compile(rf"\b{_MONTH}\s+(?:18|19|20|21)\d{{2}}\b", re.I),
    ),
    (
        "numeric_date",
        re.compile(
            r"(?<![\w.])(?:"
            r"(?:18|19|20|21)\d{2}[-/]\d{1,2}[-/]\d{1,2}|"
            r"\d{1,2}[-/]\d{1,2}[-/](?:\d{2}|\d{4})"
            r")(?![\w.])"
        ),
    ),
    ("fiscal_period", re.compile(r"\bFY\s*\d{2,4}\b", re.I)),
    (
        "quarter",
        re.compile(
            r"\b(?:Q[1-4](?!\s+(?:transistors?|connectors?|ports?|channels?))|"
            r"(?:first|second|third|fourth)\s+quarter)\b",
            re.I,
        ),
    ),
    (
        "month_range",
        re.compile(r"\bMonths?\s+\d{1,2}(?:\s*[-–—]\s*\d{1,2})?\b", re.I),
    ),
    (
        "month_reference",
        re.compile(
            rf"\b(?:in|during|since|before|after|by|from|through|until|on)\s+{_MONTH}\b",
            re.I,
        ),
    ),
    (
        "clock_time",
        re.compile(
            r"\b(?:(?:[01]?\d|2[0-3]):[0-5]\d(?:\s*[ap]\.?m\.?)?|"
            r"(?:1[0-2]|[1-9])\s*[ap]\.?m\.?|noon|midnight)\b",
            re.I,
        ),
    ),
    (
        "relative_time",
        re.compile(
            r"\b(?:next|previous|last|current|coming|following)\s+"
            r"(?:day|week|month|quarter|year)s?\b|"
            r"\b(?:today|tomorrow|yesterday|currently|upcoming|recently)\b",
            re.I,
        ),
    ),
    (
        "updated_marker",
        re.compile(r"\bUpdated\s+on\b", re.I),
    ),
)
_BARE_YEAR: Final[re.Pattern[str]] = re.compile(
    r"(?<![\w.])(?:18|19|20|21)\d{2}(?![\w.])"
)


def _bare_year_is_technical_identifier(text: str, match: re.Match[str]) -> bool:
    before = text[max(0, match.start() - 10) : match.start()].casefold()
    after = text[match.end() : match.end() + 16].casefold()
    return (
        before.rstrip().endswith(("version", "build", "matrix"))
        or bool(re.match(r"\s+by\s+\d", after))
        or bool(re.match(r"\s*[x×]\s*\d", after))
    )


def detect_forbidden_dates(text: str) -> tuple[ForbiddenDateMatch, ...]:
    """Detect temporal prose without treating ordinary technical metrics as dates."""

    candidates: list[ForbiddenDateMatch] = []
    occupied: list[tuple[int, int]] = []
    for kind, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            if any(match.start() < end and start < match.end() for start, end in occupied):
                continue
            candidates.append(
                ForbiddenDateMatch(
                    kind=kind,
                    text=match.group(0),
                    start=match.start(),
                    end=match.end(),
                )
            )
            occupied.append((match.start(), match.end()))
    for match in _BARE_YEAR.finditer(text):
        if any(match.start() < end and start < match.end() for start, end in occupied):
            continue
        if _bare_year_is_technical_identifier(text, match):
            continue
        candidates.append(
            ForbiddenDateMatch(
                kind="year",
                text=match.group(0),
                start=match.start(),
                end=match.end(),
            )
        )
    return tuple(sorted(candidates, key=lambda item: (item.start, item.end, item.kind)))


__all__ = ["ForbiddenDateMatch", "detect_forbidden_dates"]
