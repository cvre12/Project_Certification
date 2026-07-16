from __future__ import annotations

import math
import re
from collections.abc import Iterable
from typing import Final

from pydantic import BaseModel, ConfigDict, Field, computed_field

from project_report.models.input import ReportRequest, WordBudget
from project_report.paper.models import TechnicalFacts
from project_report.report.models import BaseSection, ReportIR, StructuredTable
from project_report.report.word_count import count_section_words, count_team_words
from project_report.writing_strategy.models import (
    WritingStrategy,
    WritingStrategySelection,
)


WORD_TARGET_TOLERANCE: Final[float] = 0.05


class ValidationIssue(BaseModel):
    """One deterministic machine-readable content validation failure."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]*$")
    message: str
    section_id: str | None = None


class _ValidationResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    issues: tuple[ValidationIssue, ...] = ()

    @computed_field
    @property
    def error_codes(self) -> tuple[str, ...]:
        return tuple(sorted({issue.code for issue in self.issues}))

    @computed_field
    @property
    def is_valid(self) -> bool:
        return not self.issues

    @property
    def errors(self) -> tuple[ValidationIssue, ...]:
        return self.issues


class SectionValidationReport(_ValidationResult):
    section_id: str
    word_count: int
    word_target: int
    minimum_words: int
    maximum_words: int


class ValidationReport(_ValidationResult):
    pass


class ReportValidationContext(BaseModel):
    """Frozen content policy inputs needed to validate a complete report IR."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    request: ReportRequest
    word_budget: WordBudget
    strategies: WritingStrategySelection
    allowed_fact_ids: frozenset[str] = frozenset()
    allowed_quantitative_claims: tuple[str, ...] = ()
    technical_facts: TechnicalFacts | None = None
    forbidden_source_fragments: tuple[str, ...] = ()


_CJK_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"[\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
    r"\U00020000-\U0002ffff\U00030000-\U000323af]"
)
_YEAR_PATTERN: Final[re.Pattern[str]] = re.compile(r"\b(?:18|19|20|21)\d{2}\b")
_MONTH_NAME: Final[str] = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?)"
)
_MONTH_PATTERN: Final[re.Pattern[str]] = re.compile(
    rf"\b(?:(?:in|during|since|before|after|by|from|through|until)\s+{_MONTH_NAME}\b|"
    rf"{_MONTH_NAME}\s+(?:\d{{1,2}}(?:st|nd|rd|th)?(?:,\s*)?|(?:18|19|20|21)\d{{2}})\b|"
    rf"\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH_NAME}\b)",
    re.IGNORECASE,
)
_NUMERIC_DATE_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:\d{4}[-/.]\d{1,2}(?:[-/.]\d{1,2})?|"
    r"\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})\b"
)
_QUARTER_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:(?:first|second|third|fourth)\s+quarter|"
    r"Q[1-4]\s+(?:(?:18|19|20|21)\d{2}|quarter))\b",
    re.IGNORECASE,
)
_TIMELINE_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:(?:next|previous|last|current)\s+(?:day|week|month|quarter|year)s?|"
    r"phase\s+\d+|\d+\s+(?:calendar\s+)?(?:days?|weeks?|months?|years?))\b",
    re.IGNORECASE,
)
_NUMBER_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"(?<![A-Za-z0-9])[-+]?\d+(?:[.,]\d+)*(?:\s*(?:%|percent|per\s+cent))?",
    re.IGNORECASE,
)
_NUMBERING_PREFIX_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^\s*(?:\(?\d{1,2}[.)]|[A-Za-z][.)])\s+",
    re.MULTILINE,
)
_SOURCE_ARTIFACT_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    (
        "SOURCE_ATTRIBUTION_FORBIDDEN",
        re.compile(r"\b(?:the|this)\s+(?:paper|article|publication|source document)\b", re.I),
    ),
    (
        "CITATION_FORBIDDEN",
        re.compile(r"(?:\[[0-9]+(?:\s*[-,]\s*[0-9]+)*\]|\([A-Z][A-Za-z-]+,\s*\d{4}\))"),
    ),
    (
        "PUBLICATION_METADATA_FORBIDDEN",
        re.compile(r"\b(?:doi\s*:|journal of|proceedings of|isbn\s*:)", re.I),
    ),
    (
        "PATENT_FORBIDDEN",
        re.compile(r"\b(?:patent|intellectual property|patent number|patented)\b", re.I),
    ),
    (
        "FORMULA_FORBIDDEN",
        re.compile(r"(?:\$[^$]+\$|\\(?:frac|sum|int|begin\{equation\})|\bequation\s+\(?\d+\)?)", re.I),
    ),
    (
        "FIGURE_REFERENCE_FORBIDDEN",
        re.compile(r"\b(?:figure|fig\.)\s+\d+[A-Za-z]?\b", re.I),
    ),
    (
        "SOURCE_TABLE_REFERENCE_FORBIDDEN",
        re.compile(r"\btable\s+\d+[A-Za-z]?\b", re.I),
    ),
)


def validate_visible_text(text: str) -> ValidationReport:
    """Validate English visible text against global non-negotiable boundaries."""

    issues: list[ValidationIssue] = []
    if _CJK_PATTERN.search(text):
        issues.append(
            ValidationIssue(
                code="CHINESE_FORBIDDEN",
                message="Visible report text must be English only.",
            )
        )
    if any(
        pattern.search(text)
        for pattern in (
            _YEAR_PATTERN,
            _MONTH_PATTERN,
            _NUMERIC_DATE_PATTERN,
            _QUARTER_PATTERN,
            _TIMELINE_PATTERN,
        )
    ):
        issues.append(
            ValidationIssue(
                code="DATE_FORBIDDEN",
                message="Dates, years, quarters, durations, and timelines are forbidden.",
            )
        )
    for code, pattern in _SOURCE_ARTIFACT_PATTERNS:
        if pattern.search(text):
            issues.append(
                ValidationIssue(
                    code=code,
                    message="Visible text exposes a prohibited source artifact.",
                )
            )
    return ValidationReport(issues=_deduplicate_issues(issues))


def validate_section(
    section: BaseSection,
    strategy: WritingStrategy,
    word_target: int,
) -> SectionValidationReport:
    """Validate one section without changing or resolving its frozen strategy."""

    if isinstance(word_target, bool) or not isinstance(word_target, int) or word_target < 0:
        raise ValueError("word_target must be a non-negative integer")

    section_id = _section_id(section)
    issues: list[ValidationIssue] = []
    table_count = 1 if isinstance(getattr(section, "table", None), StructuredTable) else 0
    numbering_count = len(section.numbered_items) or int(
        any(
            _NUMBERING_PREFIX_PATTERN.search(text)
            for text in _iter_section_narrative_values(section)
        )
    )

    if strategy.table_mode == "optional_choice" or strategy.numbering_mode == "optional_choice":
        issues.append(
            _issue(
                "STRATEGY_UNRESOLVED",
                "Optional strategy choices must be resolved before section generation.",
                section_id,
            )
        )
    if strategy.table_mode == "forbidden" and table_count:
        issues.append(_issue("TABLE_FORBIDDEN", "The frozen strategy forbids tables.", section_id))
    elif strategy.table_mode == "required" and not table_count:
        issues.append(_issue("TABLE_REQUIRED", "The frozen strategy requires a table.", section_id))
    if table_count != strategy.table_count:
        issues.append(
            _issue(
                "TABLE_COUNT_MISMATCH",
                f"Expected {strategy.table_count} table(s), found {table_count}.",
                section_id,
            )
        )
    if strategy.numbering_mode == "forbidden" and numbering_count:
        issues.append(
            _issue("NUMBERING_FORBIDDEN", "The frozen strategy forbids numbering.", section_id)
        )
    elif strategy.numbering_mode == "required" and not numbering_count:
        issues.append(
            _issue("NUMBERING_REQUIRED", "The frozen strategy requires numbering.", section_id)
        )

    word_count = count_section_words(section)
    minimum_words, maximum_words = word_target_bounds(word_target)
    if word_count < minimum_words:
        issues.append(
            _issue(
                "WORD_COUNT_LOW",
                f"Section has {word_count} words; minimum is {minimum_words}.",
                section_id,
            )
        )
    elif word_count > maximum_words:
        issues.append(
            _issue(
                "WORD_COUNT_HIGH",
                f"Section has {word_count} words; maximum is {maximum_words}.",
                section_id,
            )
        )

    for issue in validate_visible_text("\n".join(_iter_visible_values(section))).issues:
        issues.append(issue.model_copy(update={"section_id": section_id}))

    return SectionValidationReport(
        section_id=section_id,
        word_count=word_count,
        word_target=word_target,
        minimum_words=minimum_words,
        maximum_words=maximum_words,
        issues=_deduplicate_issues(issues),
    )


def validate_report_ir(
    report: ReportIR,
    context: ReportValidationContext,
) -> ValidationReport:
    """Validate structure, frozen policies, facts, quantities, and visible content."""

    issues: list[ValidationIssue] = []
    expected_org = context.request.organization
    organization_values = [report.team.organization]
    organization_values.extend(member.organization for member in report.team.members)
    if any(value != expected_org for value in organization_values):
        issues.append(
            _issue(
                "ORGANIZATION_NAME_CHANGED",
                "The primary organization must match the request exactly.",
            )
        )

    visible_text = "\n".join(_iter_visible_values(report))
    if _visible_organization_changed(visible_text, expected_org):
        issues.append(
            _issue(
                "ORGANIZATION_NAME_CHANGED",
                "Visible text renames or abbreviates the primary organization.",
            )
        )
    if (
        report.executive_summary.document_title is not None
        and report.executive_summary.document_title != report.document_title
    ):
        issues.append(
            _issue(
                "DOCUMENT_TITLE_MISMATCH",
                "The generated title-summary title must match the report title.",
                "executive_summary",
            )
        )

    section_inputs = (
        (report.background_goals, context.strategies.goal_presentation, context.word_budget.background_goals),
        (report.technical_solution, context.strategies.technical_solution, context.word_budget.technical_solution),
        (report.outcomes, context.strategies.outcomes, context.word_budget.outcomes),
    )
    for section, strategy, target in section_inputs:
        issues.extend(validate_section(section, strategy, target).issues)

    issues.extend(
        _validate_unstrategized_section(
            report.executive_summary,
            context.word_budget.executive_summary,
        )
    )
    issues.extend(
        _validate_unstrategized_section(report.conclusion, context.word_budget.conclusion)
    )

    team_count = count_team_words(report.team)
    team_lower, team_upper = word_target_bounds(context.word_budget.team)
    if team_count < team_lower:
        issues.append(
            _issue(
                "WORD_COUNT_LOW",
                f"Team section has {team_count} words; minimum is {team_lower}.",
                "team",
            )
        )
    elif team_count > team_upper:
        issues.append(
            _issue(
                "WORD_COUNT_HIGH",
                f"Team section has {team_count} words; maximum is {team_upper}.",
                "team",
            )
        )

    issues.extend(validate_visible_text(visible_text).issues)
    for fragment in context.forbidden_source_fragments:
        if fragment and fragment in visible_text:
            issues.append(
                _issue(
                    "PROHIBITED_SOURCE_CONTENT",
                    "Visible text reproduces content frozen as prohibited source material.",
                )
            )

    allowed_ids = set(context.allowed_fact_ids)
    if context.technical_facts is not None:
        allowed_ids.update(fact.fact_id for fact in context.technical_facts.facts)
    for section in _report_sections(report):
        invalid_ids = sorted(set(section.used_fact_ids) - allowed_ids)
        if invalid_ids:
            issues.append(
                _issue(
                    "FACT_ID_NOT_ALLOWED",
                    f"Section uses fact IDs outside the frozen allowlist: {invalid_ids}.",
                    _section_id(section),
                )
            )

    allowed_claims = list(context.allowed_quantitative_claims)
    if context.technical_facts is not None:
        allowed_claims.extend(fact.statement for fact in context.technical_facts.facts)
    allowed_number_tokens = {
        _normalize_text(number)
        for claim in allowed_claims
        for number in _NUMBER_PATTERN.findall(claim)
    }
    for number in _NUMBER_PATTERN.findall(visible_text):
        normalized_number = _normalize_text(number)
        if normalized_number not in allowed_number_tokens:
            issues.append(
                _issue(
                    "QUANTIFICATION_NOT_ALLOWED",
                    f"Quantitative claim is not supported by frozen facts: {number!r}.",
                )
            )
            break

    return ValidationReport(issues=_deduplicate_issues(issues))


def word_target_bounds(word_target: int) -> tuple[int, int]:
    """Return inclusive integer bounds for the prompt's exact five-percent tolerance."""

    return (
        math.ceil(word_target * (1.0 - WORD_TARGET_TOLERANCE)),
        math.floor(word_target * (1.0 + WORD_TARGET_TOLERANCE)),
    )


def _validate_unstrategized_section(
    section: BaseSection,
    target: int,
) -> tuple[ValidationIssue, ...]:
    section_id = _section_id(section)
    count = count_section_words(section)
    lower, upper = word_target_bounds(target)
    issues: list[ValidationIssue] = []
    if count < lower:
        issues.append(_issue("WORD_COUNT_LOW", f"Section has {count} words; minimum is {lower}.", section_id))
    elif count > upper:
        issues.append(_issue("WORD_COUNT_HIGH", f"Section has {count} words; maximum is {upper}.", section_id))
    for issue in validate_visible_text("\n".join(_iter_visible_values(section))).issues:
        issues.append(issue.model_copy(update={"section_id": section_id}))
    return _deduplicate_issues(issues)


def _report_sections(report: ReportIR) -> tuple[BaseSection, ...]:
    return (
        report.executive_summary,
        report.background_goals,
        report.technical_solution,
        report.outcomes,
        report.conclusion,
    )


def _iter_section_narrative_values(section: BaseSection) -> Iterable[str]:
    yield from section.paragraphs
    for field_name in ("goals", "modules", "outcomes"):
        yield from getattr(section, field_name, ())


def _section_id(section: BaseSection) -> str:
    name = section.__class__.__name__
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name.removesuffix("Section")).lower()


def _iter_visible_values(value: object, *, field_name: str | None = None) -> Iterable[str]:
    if field_name == "used_fact_ids":
        return
    if isinstance(value, str):
        yield value
    elif isinstance(value, BaseModel):
        for name in value.__class__.model_fields:
            yield from _iter_visible_values(getattr(value, name), field_name=name)
    elif isinstance(value, dict):
        for name, nested in value.items():
            yield from _iter_visible_values(nested, field_name=str(name))
    elif isinstance(value, (tuple, list, set, frozenset)):
        for nested in value:
            yield from _iter_visible_values(nested, field_name=field_name)


def _issue(code: str, message: str, section_id: str | None = None) -> ValidationIssue:
    return ValidationIssue(code=code, message=message, section_id=section_id)


def _deduplicate_issues(issues: Iterable[ValidationIssue]) -> tuple[ValidationIssue, ...]:
    by_key: dict[tuple[str, str | None], ValidationIssue] = {}
    for issue in issues:
        by_key.setdefault((issue.code, issue.section_id), issue)
    return tuple(by_key[key] for key in sorted(by_key, key=lambda item: (item[0], item[1] or "")))


def _normalize_text(value: str) -> str:
    return " ".join(value.casefold().replace("%", " percent ").split())


def collect_visible_text(value: object) -> str:
    """Collect visible IR strings while excluding provenance-only fact IDs."""

    return "\n".join(_iter_visible_values(value))


def quantitative_tokens(text: str) -> tuple[str, ...]:
    """Return normalized quantitative tokens using the validator grammar."""

    return tuple(_normalize_text(number) for number in _NUMBER_PATTERN.findall(text))


def _visible_organization_changed(text: str, expected: str) -> bool:
    expected_visible = expected.strip()
    expected_tokens = _organization_tokens(expected_visible)
    if not expected_tokens:
        return False
    first = expected_tokens[0]
    stopwords = {"The", "A", "An"}
    capital_token = r"(?:[A-Z][A-Za-z0-9&'.-]*|[A-Z]{2,}|&)"
    if first not in stopwords:
        pattern = re.compile(
            rf"\b(?i:{re.escape(first)})\b"
            rf"(?:[\s,]+{capital_token}){{0,{max(len(expected_tokens) - 1, 0)}}}"
        )
        for match in pattern.finditer(text):
            if not _organization_tokens_match(
                _organization_tokens(match.group(0)), expected_tokens
            ):
                return True

    suffix_pattern = re.compile(
        r"\b(?:[A-Z][A-Za-z0-9&'.-]*[ \t,]+){1,4}"
        r"(?:Corporation|Corp\.?|Company|Inc\.?|LLC|Ltd\.?|University)\b"
    )
    for match in suffix_pattern.finditer(text):
        if not _organization_tokens_match(
            _organization_tokens(match.group(0)), expected_tokens
        ):
            return True
    return False


def _organization_tokens(value: str) -> tuple[str, ...]:
    return tuple(
        token.rstrip(".'")
        for token in re.findall(r"[A-Za-z][A-Za-z0-9&'.-]*", value)
    )


def _organization_tokens_match(
    candidate: tuple[str, ...],
    expected: tuple[str, ...],
) -> bool:
    if candidate == expected:
        return True
    return bool(expected) and expected[0] in {"The", "A", "An"} and candidate == expected[1:]


__all__ = [
    "ReportValidationContext",
    "SectionValidationReport",
    "ValidationIssue",
    "ValidationReport",
    "WORD_TARGET_TOLERANCE",
    "collect_visible_text",
    "quantitative_tokens",
    "validate_report_ir",
    "validate_section",
    "validate_visible_text",
    "word_target_bounds",
]
