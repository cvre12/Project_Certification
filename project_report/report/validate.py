from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from functools import lru_cache
from typing import Final

from langid.langid import LanguageIdentifier, model as LANGID_MODEL
from pydantic import BaseModel, ConfigDict, Field, computed_field

from project_report.models.input import ReportRequest, WordBudget
from project_report.nlp.entities import EntityRecognizer
from project_report.paper.ingestion import frozen_report_authority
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
    allowed_language_exemptions: tuple[str, ...] = ()
    allowed_quantitative_claims: tuple[str, ...] = ()
    allowed_person_names: tuple[str, ...] = ()
    allowed_technical_terms: tuple[str, ...] = ()
    technical_facts: TechnicalFacts | None = None
    forbidden_source_fragments: tuple[str, ...] = ()


def validation_context_from_frozen_inputs(
    request: ReportRequest,
    budget: WordBudget,
    strategies: WritingStrategySelection,
    technical_facts: TechnicalFacts,
) -> ReportValidationContext:
    """Build report-validation authority exclusively from frozen workflow inputs."""

    allowed_fact_ids, allowed_technical_terms, prohibited_organizations = (
        frozen_report_authority(technical_facts)
    )
    allowed_quantitative_claims = tuple(
        sorted(
            {
                claim
                for fact in technical_facts.facts
                for claim in quantitative_tokens(fact.statement)
            },
            key=lambda claim: (claim.casefold(), claim),
        )
    )
    return ReportValidationContext(
        request=request,
        word_budget=budget,
        strategies=strategies,
        allowed_fact_ids=allowed_fact_ids,
        allowed_quantitative_claims=allowed_quantitative_claims,
        allowed_technical_terms=allowed_technical_terms,
        technical_facts=technical_facts,
        forbidden_source_fragments=prohibited_organizations,
    )


_CJK_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"[\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
    r"\U00020000-\U0002ffff\U00030000-\U000323af]"
)
_LATIN_WORD_PATTERN: Final[re.Pattern[str]] = re.compile(r"[^\W\d_]+", re.UNICODE)
_PERSONAL_PRONOUN_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:i|me|my|mine|myself|we|us|our|ours|ourselves|"
    r"you|your|yours|yourself|yourselves|"
    r"he|him|his|himself|she|her|hers|herself|"
    r"they|them|their|theirs|themselves)\b",
    re.IGNORECASE,
)
_TECHNICAL_ACRONYMS: Final[frozenset[str]] = frozenset(
    {
        "AI",
        "API",
        "CPU",
        "CSS",
        "CSV",
        "DNS",
        "FPGA",
        "GPU",
        "HTML",
        "HTTP",
        "HTTPS",
        "HVAC",
        "IR",
        "JSON",
        "KPI",
        "LLM",
        "ML",
        "NLP",
        "PDF",
        "PLC",
        "QA",
        "RAM",
        "ROM",
        "SCADA",
        "SDK",
        "SLA",
        "SSO",
        "SQL",
        "TCP",
        "TLS",
        "UI",
        "URI",
        "URL",
        "UUID",
        "UX",
        "XML",
    }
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
_WEEKDAY_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",
    re.IGNORECASE,
)
_CLOCK_TIME_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:noon|midnight|"
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    r"\s+o'clock|(?:[01]?\d|2[0-3]):[0-5]\d(?:\s*[ap]\.?m\.?)?|"
    r"(?:1[0-2]|[1-9])\s*[ap]\.?m\.?)\b",
    re.IGNORECASE,
)
_FISCAL_PERIOD_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:FY\s*\d{2,4}|fiscal\s+year\s+(?:\d{2,4}|"
    r"(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
    r"(?:[ -](?:one|two|three|four|five|six|seven|eight|nine))?))\b",
    re.IGNORECASE,
)
_DECADE_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:18|19|20|21)\d0s\b",
    re.IGNORECASE,
)
_CENTURY_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|"
    r"eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|"
    r"eighteenth|nineteenth|twentieth|twenty-first)\s+century\b",
    re.IGNORECASE,
)
_QUARTER_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:(?:first|second|third|fourth)\s+quarter|Q[1-4])\b",
    re.IGNORECASE,
)
_TIMELINE_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:(?:next|previous|last|current)\s+(?:day|week|month|quarter|year)s?|"
    r"(?:tomorrow|today|yesterday|currently|immediately|later|subsequently|afterwards?|"
    r"beforehand|eventually|upcoming|ongoing|soon|now|future|recently|"
    r"planned|short[ -]term|long[ -]term)|"
    r"at\s+present|"
    r"in\s+the\s+past|"
    r"(?:coming|following)\s+(?:days?|weeks?|months?|quarters?|years?)|"
    r"(?:every|each|per|twice\s+per)\s+(?:day|week|month|quarter|year)|"
    r"every\s+other\s+(?:day|week|month|quarter|year)|"
    r"(?:on\s+)?alternate\s+(?:days?|weeks?|months?|quarters?|years?)|"
    r"(?:first|second|third|fourth|next|prior|previous|later|initial|final)"
    r"(?:\s+[a-z]+){0,3}\s+phase|"
    r"phase\s+(?:[A-Z]|\d+|one|two|three|four|next|prior|initial|final)|"
    r"(?:updates?|updated|updating)|"
    r"(?:schedule|scheduled|scheduling|timeline|deadline|milestone)s?|"
    r"(?:then|chronologically|chronology|sequentially|sequential|in\s+sequence|"
    r"sequence\s+timing)|"
    r"(?:hourly|daily|weekly|biweekly|fortnightly|monthly|bimonthly|quarterly|"
    r"semiannually|biannually|annually|yearly))\b",
    re.IGNORECASE,
)
_DURATION_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:(?:half|quarter)\s+(?:a\s+)?"
    r"(?:seconds?|minutes?|hours?|days?|weeks?|months?|quarters?|years?)|"
    r"(?:a|an)[ -](?:minutes?|hours?|days?|weeks?|months?|quarters?|years?)|"
    r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|"
    r"thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|several|many|few|"
    r"multiple|couple)(?:[ -](?:calendar[ -])?)"
    r"(?:seconds?|minutes?|hours?|days?|weeks?|months?|quarters?|years?))\b",
    re.IGNORECASE,
)
_TEMPORAL_SEASON_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\b(?:in|during|by|before|after|through|until)\s+"
    r"(?:spring|summer|autumn|fall|winter)\b",
    re.IGNORECASE,
)
_VULGAR_FRACTIONS: Final[Mapping[str, str]] = {
    "¼": "1/4",
    "½": "1/2",
    "¾": "3/4",
    "⅐": "1/7",
    "⅑": "1/9",
    "⅒": "1/10",
    "⅓": "1/3",
    "⅔": "2/3",
    "⅕": "1/5",
    "⅖": "2/5",
    "⅗": "3/5",
    "⅘": "4/5",
    "⅙": "1/6",
    "⅚": "5/6",
    "⅛": "1/8",
    "⅜": "3/8",
    "⅝": "5/8",
    "⅞": "7/8",
}
_VULGAR_FRACTION_CHARACTERS: Final[frozenset[str]] = frozenset(
    _VULGAR_FRACTIONS
)
_NUMERIC_QUANTITY_BODY: Final[str] = (
    r"[+\-−]?(?:"
    r"(?:\d+[ \t]+\d+/\d+)|(?:\d+[¼½¾⅐⅑⅒⅓⅔⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞])|"
    r"[¼½¾⅐⅑⅒⅓⅔⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞]|(?:\d+/\d+)|"
    r"(?:(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?)|"
    r"(?:\d{1,3}(?:\.\d{3}){2,})|(?:\.\d+)|"
    r"(?:\d+(?:[.,]\d+)?))(?:[eE][+\-−]?\d+)?)"
    r"(?:[x×]\d+(?:[.,]\d+)?(?:[eE][+\-−]?\d+)?)*"
)
_QUANTITY_UNIT_BODY: Final[str] = (
    r"(?:%|per[ \t]+cent|percent|"
    r"(?!and\b)[A-Za-zµμ°][A-Za-z0-9µμ°⁰¹²³⁴⁵⁶⁷⁸⁹⁻·/^*\-]*)"
)
_CARDINAL_WORDS: Final[Mapping[str, int]] = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
_ORDINAL_WORDS: Final[Mapping[str, int]] = {
    "first": 1,
    "second": 2,
    "third": 3,
    "fourth": 4,
    "fifth": 5,
    "sixth": 6,
    "seventh": 7,
    "eighth": 8,
    "ninth": 9,
    "tenth": 10,
    "eleventh": 11,
    "twelfth": 12,
    "thirteenth": 13,
    "fourteenth": 14,
    "fifteenth": 15,
    "sixteenth": 16,
    "seventeenth": 17,
    "eighteenth": 18,
    "nineteenth": 19,
    "twentieth": 20,
    "thirtieth": 30,
    "fortieth": 40,
    "fiftieth": 50,
    "sixtieth": 60,
    "seventieth": 70,
    "eightieth": 80,
    "ninetieth": 90,
    "hundredth": 100,
    "thousandth": 1_000,
    "millionth": 1_000_000,
}
_CARDINAL_WORD_BODY: Final[str] = (
    r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|"
    r"twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
    r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|"
    r"thousand|million)"
)
_ORDINAL_WORD_BODY: Final[str] = (
    r"(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|"
    r"eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|"
    r"eighteenth|nineteenth|twentieth|thirtieth|fortieth|fiftieth|sixtieth|"
    r"seventieth|eightieth|ninetieth|hundredth|thousandth|millionth)"
)
_CARDINAL_SCALE_BODY: Final[str] = r"(?:hundred|thousand|million)"
_CARDINAL_SEQUENCE_BODY: Final[str] = (
    rf"{_CARDINAL_WORD_BODY}(?:[ -]+{_CARDINAL_WORD_BODY})*"
)
_WORD_QUANTITY_BODY: Final[str] = (
    rf"(?:a[ \t]+dozen|half(?:[ \t]+a)?|"
    rf"(?:{_CARDINAL_WORD_BODY}[ -]+)*{_CARDINAL_SCALE_BODY}"
    rf"[ -]+and[ -]+(?:{_CARDINAL_WORD_BODY}[ -]+)*{_ORDINAL_WORD_BODY}|"
    rf"(?:{_CARDINAL_WORD_BODY}[ -]+)*{_ORDINAL_WORD_BODY}|"
    rf"(?:{_CARDINAL_WORD_BODY}[ -]+)*{_CARDINAL_SCALE_BODY}"
    rf"[ -]+and[ -]+{_CARDINAL_SEQUENCE_BODY}|"
    rf"{_CARDINAL_SEQUENCE_BODY})"
)
_QUANTITY_PATTERN: Final[re.Pattern[str]] = re.compile(
    rf"(?<![\w])(?:"
    r"(?P<multiplier_word>doubles?|doubled|doubling|twice|triples?)"
    r"(?!-[A-Za-z])|"
    rf"(?P<word_number>{_WORD_QUANTITY_BODY})"
    rf"(?:(?P<word_separator>[ \t]*(?:to|[-–—])[ \t]*)"
    rf"(?P<second_word_number>{_WORD_QUANTITY_BODY}))?"
    rf"(?P<word_unit>(?:[ \t]*{_QUANTITY_UNIT_BODY})?)"
    r"(?!-[A-Za-z])|"
    r"(?:(?P<currency_code>USD|EUR|GBP|CNY|JPY|RMB|INR)[ \t]+|"
    r"(?P<currency>[$€£¥₹])[ \t]*)?"
    rf"(?P<number>{_NUMERIC_QUANTITY_BODY})"
    rf"(?:(?P<separator>[ \t]*(?::|[-–—]|to)[ \t]*)"
    rf"(?P<second_number>{_NUMERIC_QUANTITY_BODY}))?"
    rf"(?P<unit>(?:[ \t]*{_QUANTITY_UNIT_BODY})?)"
    r")(?![\w])",
    re.IGNORECASE,
)
_NUMBERING_PREFIX_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^\s*(?:\(?\d{1,2}[.)]|[A-Za-z][.)])\s+",
    re.MULTILINE,
)
_SOURCE_NOUNS: Final[frozenset[str]] = frozenset(
    {
        "article",
        "articles",
        "finding",
        "findings",
        "paper",
        "papers",
        "publication",
        "publications",
        "report",
        "reports",
        "research",
        "studies",
        "study",
    }
)
_SOURCE_DOCUMENT_NOUNS: Final[frozenset[str]] = frozenset(
    {"document", "documents"}
)
_SOURCE_ACTOR_NOUNS: Final[frozenset[str]] = frozenset(
    {"author", "authors", "researcher", "researchers", "scholar", "scholars"}
)
_SOURCE_BRIDGE_WORDS: Final[frozenset[str]] = frozenset(
    {
        "are",
        "be",
        "been",
        "being",
        "can",
        "could",
        "did",
        "do",
        "does",
        "had",
        "has",
        "have",
        "is",
        "may",
        "might",
        "must",
        "never",
        "not",
        "shall",
        "should",
        "was",
        "were",
        "will",
        "would",
    }
)
_SOURCE_REPORTING_VERBS: Final[frozenset[str]] = frozenset(
    {
        "analyze", "analyzed", "analyzes", "analyzing",
        "conclude", "concluded", "concludes", "concluding",
        "define", "defined", "defines", "defining",
        "demonstrate", "demonstrated", "demonstrates", "demonstrating",
        "describe", "described", "describes", "describing",
        "document", "documented", "documents", "documenting",
        "establish", "established", "establishes", "establishing",
        "evaluate", "evaluated", "evaluates", "evaluating",
        "examine", "examined", "examines", "examining",
        "explain", "explained", "explains", "explaining",
        "find", "finding", "finds", "found",
        "identify", "identified", "identifies", "identifying",
        "indicate", "indicated", "indicates", "indicating",
        "introduce", "introduced", "introduces", "introducing",
        "observe", "observed", "observes", "observing",
        "present", "presented", "presenting", "presents",
        "propose", "proposed", "proposes", "proposing",
        "report", "reported", "reporting", "reports",
        "show", "showed", "showing", "shown", "shows",
        "state", "stated", "states", "stating",
        "suggest", "suggested", "suggesting", "suggests",
    }
)
_SOURCE_WALK_TOKEN_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"[A-Za-z]+(?:['’][A-Za-z]+)?|[^\w\s]"
)
_SOURCE_BRIDGE_CONTRACTIONS: Final[Mapping[str, tuple[str, str]]] = {
    "hasn't": ("has", "not"),
    "haven't": ("have", "not"),
    "hadn't": ("had", "not"),
    "isn't": ("is", "not"),
    "aren't": ("are", "not"),
    "wasn't": ("was", "not"),
    "weren't": ("were", "not"),
    "doesn't": ("does", "not"),
    "don't": ("do", "not"),
    "didn't": ("did", "not"),
    "can't": ("can", "not"),
    "cannot": ("can", "not"),
    "couldn't": ("could", "not"),
    "shan't": ("shall", "not"),
    "won't": ("will", "not"),
    "wouldn't": ("would", "not"),
    "shouldn't": ("should", "not"),
    "mustn't": ("must", "not"),
    "mayn't": ("may", "not"),
    "mightn't": ("might", "not"),
}
_SOURCE_BRIDGE_NO_STANDARD_NEGATIVE_CONTRACTION: Final[frozenset[str]] = (
    frozenset({"be", "been", "being", "never", "not"})
)
_SOURCE_ARTIFACT_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    (
        "CITATION_FORBIDDEN",
        re.compile(
            r"(?:\[[0-9]+(?:\s*[-,]\s*[0-9]+)*\]|"
            r"\([A-Z][A-Za-z-]+,\s*\d{4}\)|"
            r"\b[A-Z][A-Za-z-]+\s+et\s+al\.?)"
        ),
    ),
    (
        "PUBLICATION_METADATA_FORBIDDEN",
        re.compile(
            r"\b(?:doi\s*:|journal of|proceedings of|isbn\s*:|conference|"
            r"manuscript|preprint|thesis|dissertation|"
            r"(?:the|this|an|paper)\s+abstract\s+"
            r"[a-z]+(?:s|ed)\s+(?:a|an|the|that|this|these|those|how|whether)\b|"
            r"published\s+in|"
            r"volume\s+\d+\s*,?\s+issue\s+\d+|"
            r"vol\.?\s+\d+\s*,?\s+no\.?\s+\d+)\b",
            re.I,
        ),
    ),
    (
        "PATENT_FORBIDDEN",
        re.compile(r"\b(?:patent|intellectual property|patent number|patented)\b", re.I),
    ),
    (
        "FORMULA_FORBIDDEN",
        re.compile(
            r"(?:\$[^$]+\$|\\(?:frac|sum|int|begin\{equation\})|"
            r"\b[A-Za-z]\s*=\s*(?:[A-Za-z]{2,}|"
            r"[A-Za-z]+(?:[+\-*/^]\s*[A-Za-z0-9]+)+|"
            r"[A-Za-z]+(?:\^?\d+|[⁰¹²³⁴⁵⁶⁷⁸⁹]+))|"
            r"\b(?:formula|equation(?:\s+\(?\d+\)?)?)\b)",
            re.I,
        ),
    ),
    (
        "FIGURE_REFERENCE_FORBIDDEN",
        re.compile(
            r"\b(?:caption|figure(?:\s+(?:content|\d+[A-Za-z]?))?|"
            r"fig\.\s*\d+[A-Za-z]?)\b",
            re.I,
        ),
    ),
    (
        "SOURCE_TABLE_REFERENCE_FORBIDDEN",
        re.compile(r"\btable\s+\d+[A-Za-z]?\b", re.I),
    ),
)


def validate_visible_text(
    text: str,
    *,
    language_exemptions: Iterable[str] = (),
    output_language: str = "English",
) -> ValidationReport:
    """Validate English visible text against global non-negotiable boundaries."""

    if output_language != "English":
        raise ValueError("output_language must be the frozen value 'English'")
    issues: list[ValidationIssue] = []
    language_text = _remove_language_exemptions(text, language_exemptions)
    if _CJK_PATTERN.search(language_text):
        issues.append(
            ValidationIssue(
                code="CHINESE_FORBIDDEN",
                message="Visible report text must be English only.",
            )
        )
    if _contains_non_latin_script(language_text):
        issues.append(
            ValidationIssue(
                code="NON_ENGLISH_SCRIPT_FORBIDDEN",
                message="Visible report text contains a non-Latin writing script.",
            )
        )
    if _contains_non_english_latin_text(language_text):
        issues.append(
            ValidationIssue(
                code="NON_ENGLISH_TEXT_FORBIDDEN",
                message="Visible report text must be English only.",
            )
        )
    if validate_personal_pronouns(text):
        issues.append(
            ValidationIssue(
                code="PERSONAL_PRONOUN_FORBIDDEN",
                message="Visible report text must use an impersonal technical voice.",
            )
        )
    if _contains_future_modal(text) or any(
        pattern.search(text)
        for pattern in (
            _YEAR_PATTERN,
            _MONTH_PATTERN,
            _NUMERIC_DATE_PATTERN,
            _WEEKDAY_PATTERN,
            _CLOCK_TIME_PATTERN,
            _FISCAL_PERIOD_PATTERN,
            _DECADE_PATTERN,
            _CENTURY_PATTERN,
            _QUARTER_PATTERN,
            _TIMELINE_PATTERN,
            _DURATION_PATTERN,
            _TEMPORAL_SEASON_PATTERN,
        )
    ):
        issues.append(
            ValidationIssue(
                code="DATE_FORBIDDEN",
                message="Dates, years, quarters, durations, and timelines are forbidden.",
            )
        )
    if contains_source_attribution(text):
        issues.append(
            ValidationIssue(
                code="SOURCE_ATTRIBUTION_FORBIDDEN",
                message="Visible text exposes prohibited source attribution.",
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


def contains_source_attribution(text: str) -> bool:
    """Return whether visible text contains deterministic source attribution."""

    tokens = _source_walk_tokens(text)
    for index, token in enumerate(tokens):
        if token == "according" and index + 1 < len(tokens) and tokens[index + 1] == "to":
            return True
        if token == "prior" and index + 1 < len(tokens) and tokens[index + 1] == "research":
            return True
        source_end = _source_noun_end(tokens, index)
        if source_end is not None:
            if source_end < len(tokens) and tokens[source_end] == "by":
                return True
            if _bridge_reaches_reporting_verb(tokens, source_end):
                return True
        if token in _SOURCE_ACTOR_NOUNS and _bridge_reaches_reporting_verb(
            tokens, index + 1
        ):
            return True
    return False


def _source_walk_tokens(text: str) -> tuple[str, ...]:
    tokens: list[str] = []
    for match in _SOURCE_WALK_TOKEN_PATTERN.finditer(text):
        token = match.group(0).casefold()
        contraction = _SOURCE_BRIDGE_CONTRACTIONS.get(
            token.replace("’", "'")
        )
        if contraction is None:
            tokens.append(token)
        else:
            tokens.extend(contraction)
    return tuple(tokens)


def _source_noun_end(tokens: tuple[str, ...], index: int) -> int | None:
    token = tokens[index]
    if token in _SOURCE_NOUNS:
        return index + 1
    if (
        token == "source"
        and index + 1 < len(tokens)
        and tokens[index + 1] in _SOURCE_DOCUMENT_NOUNS
    ):
        return index + 2
    return None


def _bridge_reaches_reporting_verb(
    tokens: tuple[str, ...],
    index: int,
) -> bool:
    while index < len(tokens):
        token = tokens[index]
        if token in _SOURCE_REPORTING_VERBS:
            return True
        if token in _SOURCE_BRIDGE_WORDS or (
            token.isalpha() and token.endswith("ly")
        ):
            index += 1
            continue
        return False
    return False


def _contains_future_modal(text: str) -> bool:
    tokens = tuple(
        match.group(0)
        for match in re.finditer(r"\b[A-Za-z][A-Za-z'’-]*\b", text)
    )
    determiners = {
        "a",
        "an",
        "her",
        "his",
        "my",
        "our",
        "that",
        "the",
        "their",
        "this",
        "your",
    }
    for index, token in enumerate(tokens):
        modal = token.casefold()
        if modal not in {"shall", "will"} or index + 1 >= len(tokens):
            continue
        next_token = tokens[index + 1]
        if modal == "shall":
            return True
        if token == "Will" and next_token[:1].isupper():
            continue
        previous = tokens[index - 1].casefold() if index else ""
        if previous in determiners:
            continue
        next_normalized = next_token.casefold()
        if next_normalized == "not":
            return True
        if next_normalized.endswith(("ed", "ing", "s")):
            continue
        return True
    return False


def validate_section(
    section: BaseSection,
    strategy: WritingStrategy,
    word_target: int,
    language_exemptions: Iterable[str] = (),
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

    for issue in validate_visible_text(
        "\n".join(_iter_visible_values(section)),
        language_exemptions=language_exemptions,
    ).issues:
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
    *,
    context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> ValidationReport:
    """Validate structure, frozen policies, facts, quantities, and visible content."""

    issues: list[ValidationIssue] = []
    expected_org = context.request.organization
    language_exemptions = (
        context.request.name,
        expected_org,
        *context.allowed_language_exemptions,
        *context.allowed_person_names,
        *context.allowed_technical_terms,
    )
    exact_person_names = {
        context.request.name,
        *(name for name in context.allowed_person_names if name),
    }
    if any(
        member.full_name not in exact_person_names
        for member in report.team.members
    ):
        issues.append(
            _issue(
                "PERSON_NAME_CHANGED",
                "Team member names must match the frozen person-name authority.",
                "team",
            )
        )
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
    if _visible_organization_changed(
        visible_text,
        expected_org,
        context.allowed_technical_terms,
    ):
        issues.append(
            _issue(
                "ORGANIZATION_NAME_CHANGED",
                "Visible text renames or abbreviates the primary organization.",
            )
        )
    if _contains_unauthorized_detected_entity(
        report,
        context=context,
        entity_recognizer=entity_recognizer,
    ):
        issues.append(
            _issue(
                "ORGANIZATION_NAME_CHANGED",
                "Visible text contains an entity outside the frozen authority.",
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
        issues.extend(
            validate_section(
                section,
                strategy,
                target,
                language_exemptions,
            ).issues
        )

    issues.extend(
        _validate_unstrategized_section(
            report.executive_summary,
            context.word_budget.executive_summary,
            language_exemptions,
        )
    )
    issues.extend(
        _validate_unstrategized_section(
            report.conclusion,
            context.word_budget.conclusion,
            language_exemptions,
        )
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

    issues.extend(
        validate_visible_text(
            visible_text,
            language_exemptions=language_exemptions,
            output_language=context.request.output_language,
        ).issues
    )
    normalized_visible = _normalize_for_fragment_match(visible_text)
    for fragment in _prohibited_source_fragments(context):
        normalized_fragment = _normalize_for_fragment_match(fragment)
        if normalized_fragment and (
            f" {normalized_fragment} " in f" {normalized_visible} "
        ):
            issues.append(
                _issue(
                    "PROHIBITED_SOURCE_CONTENT",
                    "Visible text reproduces content frozen as prohibited source material.",
                )
            )
    if _contains_prohibited_author_reference(visible_text, context):
        issues.append(
            _issue(
                "PROHIBITED_SOURCE_CONTENT",
                "Visible text exposes a prohibited author reference.",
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
        token for claim in allowed_claims for token in quantitative_tokens(claim)
    }
    for quantity in quantitative_tokens(visible_text):
        if quantity not in allowed_number_tokens:
            issues.append(
                _issue(
                    "QUANTIFICATION_NOT_ALLOWED",
                    f"Quantitative claim is not supported by frozen facts: {quantity!r}.",
                )
            )
            break

    return ValidationReport(issues=_deduplicate_issues(issues))


def word_target_bounds(word_target: int) -> tuple[int, int]:
    """Return inclusive integer bounds for the prompt's exact five-percent tolerance."""

    return (
        (word_target * 95 + 99) // 100,
        word_target * 105 // 100,
    )


def _validate_unstrategized_section(
    section: BaseSection,
    target: int,
    language_exemptions: Iterable[str] = (),
) -> tuple[ValidationIssue, ...]:
    section_id = _section_id(section)
    count = count_section_words(section)
    lower, upper = word_target_bounds(target)
    issues: list[ValidationIssue] = []
    if count < lower:
        issues.append(_issue("WORD_COUNT_LOW", f"Section has {count} words; minimum is {lower}.", section_id))
    elif count > upper:
        issues.append(_issue("WORD_COUNT_HIGH", f"Section has {count} words; maximum is {upper}.", section_id))
    for issue in validate_visible_text(
        "\n".join(_iter_visible_values(section)),
        language_exemptions=language_exemptions,
    ).issues:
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


def _normalize_for_fragment_match(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.sub(r"[^\w]+", " ", normalized).replace("_", " ").split())


def _prohibited_source_fragments(context: ReportValidationContext) -> tuple[str, ...]:
    fragments = list(context.forbidden_source_fragments)
    if context.technical_facts is not None:
        prohibited = context.technical_facts.prohibited
        for field_name in prohibited.__class__.model_fields:
            value = getattr(prohibited, field_name)
            if isinstance(value, str):
                fragments.append(value)
            elif isinstance(value, tuple):
                fragments.extend(item for item in value if isinstance(item, str))
    return tuple(fragment for fragment in fragments if fragment)


def _contains_prohibited_author_reference(
    text: str,
    context: ReportValidationContext,
) -> bool:
    if context.technical_facts is None:
        return False
    authors = context.technical_facts.prohibited.authors
    for author in authors:
        surname = _author_surname(author)
        if not surname:
            continue
        escaped = re.escape(surname)
        predicate = r"(?:[a-z]+(?:s|ed)|found|said|wrote)"
        object_marker = r"(?:a|an|the|that|this|these|those|how|whether)"
        pattern = re.compile(
            rf"\b(?:according\s+to\s+{escaped}\b|"
            rf"{escaped}(?:\s+et\s+al\.?|\s+and\s+colleagues)\b|"
            rf"{escaped}['’]s\s+(?:analysis|findings|paper|publication|"
            rf"report|research|study|work)\b|"
            rf"{escaped}\s+{predicate}\s+{object_marker}\b|"
            rf"according\s+to\s+{escaped}\b|"
            rf"(?:[a-z]+ed|found|said|written)\s+by\s+{escaped}\b)",
            re.IGNORECASE,
        )
        if pattern.search(text):
            return True
    return False


def _author_surname(author: str) -> str:
    name_part = author.partition(",")[0] if "," in author else author
    tokens = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'’.-]*", name_part)
    while tokens and tokens[-1].casefold().rstrip(".") in {
        "ii",
        "iii",
        "iv",
        "jr",
        "sr",
    }:
        tokens.pop()
    if not tokens:
        return ""
    surname = tokens[-1].strip(".'’-")
    return surname if len(surname) >= 3 else ""


def _contains_non_latin_script(text: str) -> bool:
    for character in text:
        if not unicodedata.category(character).startswith("L"):
            continue
        if _CJK_PATTERN.fullmatch(character):
            continue
        name = unicodedata.name(character, "")
        if "LATIN" not in name and name != "MICRO SIGN":
            return True
    return False


def _contains_non_english_latin_text(text: str) -> bool:
    return any(
        _contains_non_english_latin_segment(segment)
        for segment in text.splitlines()
        if segment.strip()
    )


def _contains_non_english_latin_segment(text: str) -> bool:
    latin_text = "".join(
        character
        if (
            (
                unicodedata.category(character).startswith("L")
                and (
                    "LATIN" in unicodedata.name(character, "")
                    or unicodedata.name(character, "") == "MICRO SIGN"
                )
            )
            or unicodedata.category(character).startswith("M")
            or character.isascii()
        )
        else " "
        for character in text
    )
    classifier_text = _mask_language_exempt_tokens(latin_text)
    normalized = unicodedata.normalize("NFKD", classifier_text)
    without_marks = "".join(
        character
        for character in normalized
        if not unicodedata.combining(character)
    )
    raw_tokens = tuple(_LATIN_WORD_PATTERN.findall(without_marks))
    if not raw_tokens:
        return False
    if (
        2 <= len(raw_tokens) <= 3
        and all(token[:1].isupper() and token[1:].islower() for token in raw_tokens)
    ):
        return True
    language, confidence = _language_identifier().classify(classifier_text.casefold())
    if len(raw_tokens) < 4:
        return language != "en" and confidence >= 0.50
    if language != "en" and confidence >= 0.85 and any(
        not character.isascii()
        and (
            unicodedata.category(character).startswith("L")
            or unicodedata.category(character).startswith("M")
        )
        for character in classifier_text
    ):
        return True
    for index in range(len(raw_tokens) - 3):
        window = " ".join(raw_tokens[index : index + 4])
        window_language, window_confidence = _language_identifier().classify(window)
        if window_language != "en" and window_confidence >= 0.95:
            return True
    return False


def _mask_language_exempt_tokens(text: str) -> str:
    masked = list(text)

    def mask_span(start: int, end: int) -> None:
        masked[start:end] = " " * (end - start)

    for match in re.finditer(r"\b[A-Za-z][A-Za-z0-9._:/+\-]*\d[A-Za-z0-9._:/+\-]*\b", text):
        mask_span(*match.span())
    for match in re.finditer(r"\b[A-Z]{2,20}\b", text):
        if match.group(0) in _TECHNICAL_ACRONYMS:
            mask_span(*match.span())
    if re.search(r"\bdie[ \t]+casting\b", text, re.IGNORECASE):
        for match in re.finditer(r"\bdie\b", text, re.IGNORECASE):
            mask_span(*match.span())
    return "".join(masked)


@lru_cache(maxsize=1)
def _language_identifier() -> LanguageIdentifier:
    identifier = LanguageIdentifier.from_modelstring(
        LANGID_MODEL,
        norm_probs=True,
    )
    return identifier


def _remove_language_exemptions(
    text: str,
    exemptions: Iterable[str],
) -> str:
    language_text = text
    for exemption in sorted(
        {item for item in exemptions if item},
        key=len,
        reverse=True,
    ):
        prefix = r"(?<!\w)" if exemption[:1].isalnum() else ""
        suffix = r"(?!\w)" if exemption[-1:].isalnum() else ""
        language_text = re.sub(
            f"{prefix}{re.escape(exemption)}{suffix}",
            " ",
            language_text,
        )
    return language_text


def collect_visible_text(value: object) -> str:
    """Collect visible IR strings while excluding provenance-only fact IDs."""

    return "\n".join(_iter_visible_values(value))


def validate_personal_pronouns(text: str) -> tuple[str, ...]:
    """Return forbidden personal-pronoun tokens in source order."""

    return tuple(match.group(0) for match in _PERSONAL_PRONOUN_PATTERN.finditer(text))


def is_numeric_quantity_sign(text: str, index: int) -> bool:
    """Return whether ``text[index]`` signs a supported numeric quantity start."""

    if not 0 <= index < len(text) or text[index] not in {"+", "-", "−"}:
        return False
    if index > 0 and (text[index - 1].isalnum() or text[index - 1] == "_"):
        return False
    unsigned_index = index + 1
    if unsigned_index >= len(text):
        return False
    unsigned_start = text[unsigned_index]
    if unsigned_start.isdecimal() or unsigned_start in _VULGAR_FRACTION_CHARACTERS:
        return True
    return (
        unsigned_start == "."
        and unsigned_index + 1 < len(text)
        and text[unsigned_index + 1].isdecimal()
    )


def quantitative_tokens(text: str) -> tuple[str, ...]:
    """Return normalized quantitative tokens using the validator grammar."""

    return tuple(
        _canonical_quantity(match)
        for match in _QUANTITY_PATTERN.finditer(text)
        if not _is_non_quantitative_multiplier_idiom(text, match)
    )


def _is_non_quantitative_multiplier_idiom(
    text: str,
    match: re.Match[str],
) -> bool:
    multiplier = match.group("multiplier_word")
    if multiplier is None:
        return False
    normalized = multiplier.casefold()
    if normalized in {"double", "doubles"} and re.match(
        r"\s+as\b",
        text[match.end() :],
        re.IGNORECASE,
    ):
        return True
    if normalized == "twice":
        prefix = text[: match.start()]
        if re.search(r"\bthink\s*$", prefix, re.IGNORECASE):
            return True
    return False


def _canonical_quantity(match: re.Match[str]) -> str:
    multiplier_word = match.group("multiplier_word")
    if multiplier_word is not None:
        return "3x" if multiplier_word.casefold().startswith("triple") else "2x"
    raw_word_number = match.group("word_number")
    if raw_word_number is not None:
        number = _canonical_word_number(raw_word_number)
        second_word_number = match.group("second_word_number")
        if second_word_number is not None:
            number = f"{number}-{_canonical_word_number(second_word_number)}"
        raw_unit = match.group("word_unit")
        if (
            second_word_number is None
            and _ORDINAL_WORDS.get(
                raw_word_number.casefold().replace("-", " ").split()[-1]
            )
            is not None
            and raw_unit
            and raw_unit.casefold().strip() not in {"%", "percent", "per cent"}
        ):
            raw_unit = None
        return _canonical_quantity_unit(number, raw_unit)

    raw_number = match.group("number")
    if raw_number is None:
        raise AssertionError("quantity match omitted both numeric and word branches")
    number = _canonical_numeric_quantity(raw_number)
    second_number = match.group("second_number")
    if second_number is not None:
        separator = match.group("separator") or ""
        canonical_separator = ":" if ":" in separator else "-"
        number = (
            f"{number}{canonical_separator}"
            f"{_canonical_numeric_quantity(second_number)}"
        )
    currency = match.group("currency")
    if currency:
        number = f"{currency}{number}"
    currency_code = match.group("currency_code")
    if currency_code:
        number = f"{currency_code.casefold()} {number}"
    return _canonical_quantity_unit(number, match.group("unit"))


def _canonical_numeric_quantity(raw_number: str) -> str:
    raw_number = raw_number.replace("−", "-").replace("×", "x")
    sign = ""
    unsigned = raw_number
    if unsigned[:1] in {"+", "-"}:
        sign, unsigned = unsigned[0], unsigned[1:]
    if unsigned[-1:] in _VULGAR_FRACTIONS and len(unsigned) > 1:
        unsigned = f"{unsigned[:-1]} {_VULGAR_FRACTIONS[unsigned[-1]]}"
    else:
        unsigned = _VULGAR_FRACTIONS.get(unsigned, unsigned.casefold())
    if unsigned.startswith("."):
        unsigned = f"0{unsigned}"
    return f"{sign}{unsigned}"


def _canonical_quantity_unit(number: str, raw_unit: str | None) -> str:
    if not raw_unit:
        return number
    separated = bool(raw_unit[:1].isspace())
    unit = " ".join(raw_unit.casefold().split())
    if unit in {"%", "percent", "per cent"}:
        return f"{number} percent"
    separator = " " if separated else ""
    return f"{number}{separator}{unit}"


def _canonical_word_number(raw_number: str) -> str:
    normalized = " ".join(
        raw_number.casefold().replace("-", " ").split()
    )
    if normalized == "a dozen":
        return "12"
    if normalized in {"half", "half a"}:
        return "0.5"
    tokens = [token for token in normalized.split() if token != "and"]
    ordinal = _ORDINAL_WORDS.get(tokens[-1])
    if ordinal is not None:
        prefix = _cardinal_word_value(tokens[:-1])
        return _format_ordinal(prefix + ordinal)
    return str(_cardinal_word_value(tokens))


def _cardinal_word_value(tokens: list[str]) -> int:
    total = 0
    current = 0
    for token in tokens:
        if token in _CARDINAL_WORDS:
            current += _CARDINAL_WORDS[token]
        elif token == "hundred":
            current = max(current, 1) * 100
        elif token == "thousand":
            total += max(current, 1) * 1_000
            current = 0
        elif token == "million":
            total += max(current, 1) * 1_000_000
            current = 0
        else:
            raise AssertionError(f"unsupported word-number token: {token}")
    return total + current


def _format_ordinal(value: int) -> str:
    if 10 <= value % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(value % 10, "th")
    return f"{value}{suffix}"


def _visible_organization_changed(
    text: str,
    expected: str,
    allowed_technical_terms: Iterable[str],
) -> bool:
    expected_tokens = _organization_tokens(expected.strip())
    if not expected_tokens:
        return False
    allowed_technical_entities = {
        tuple(token.casefold() for token in _organization_tokens(term))
        for term in allowed_technical_terms
        if term
    }
    first = expected_tokens[0]
    organization_suffixes = {
        "Agency",
        "Association",
        "Authority",
        "Company",
        "Consortium",
        "Corp",
        "Corporation",
        "Council",
        "Department",
        "Foundation",
        "Inc",
        "Institute",
        "Laboratory",
        "Lab",
        "Labs",
        "LLC",
        "Ltd",
        "Ministry",
        "University",
    }
    organization_suffix_forms = organization_suffixes | {
        "Agencies",
        "Associations",
        "Authorities",
        "Companies",
        "Consortia",
        "Consortiums",
        "Corporations",
        "Councils",
        "Departments",
        "Foundations",
        "Institutes",
        "Laboratories",
        "Ministries",
        "Universities",
    }
    capital_token = r"(?:[A-Z][A-Za-z0-9&'.-]*|[A-Z]{2,}|&)"
    if first not in {"The", "A", "An"}:
        same_prefix = re.compile(
            rf"\b(?i:{re.escape(first)})\b"
            rf"(?:[ \t,]+{capital_token}){{0,{max(len(expected_tokens) + 2, 3)}}}"
        )
        for match in same_prefix.finditer(text):
            candidate = _organization_tokens(match.group(0))
            if candidate == expected_tokens:
                continue
            if candidate[: len(expected_tokens)] != expected_tokens:
                return True
            extension = candidate[len(expected_tokens) :]
            if extension:
                return True

    suffix_names = "|".join(
        re.escape(suffix)
        for suffix in sorted(organization_suffix_forms, key=len, reverse=True)
    )
    suffix_pattern = re.compile(
        rf"\b(?:[A-Z][A-Za-z0-9&'.-]*[ \t,]+){{1,5}}(?:{suffix_names})\.?\b"
        r"(?=(?:['’]s)?(?:[ \t]+[a-z][a-z-]*\b|[.,;:]|$))"
    )
    for match in suffix_pattern.finditer(text):
        candidate = _organization_tokens(match.group(0))
        if tuple(token.casefold() for token in candidate) in allowed_technical_entities:
            continue
        if not _organization_tokens_match(candidate, expected_tokens):
            return True

    technical_acronyms = {
        "AI",
        "API",
        "CPU",
        "CSS",
        "CSV",
        "DNS",
        "FPGA",
        "GPU",
        "HTML",
        "HTTP",
        "HTTPS",
        "HVAC",
        "IR",
        "JSON",
        "KPI",
        "LLM",
        "ML",
        "NLP",
        "PDF",
        "PLC",
        "QA",
        "RAM",
        "ROM",
        "SCADA",
        "SDK",
        "SLA",
        "SSO",
        "SQL",
        "TCP",
        "TLS",
        "UI",
        "UX",
        "URL",
        "URI",
        "UUID",
        "XML",
    }
    acronym_pattern = re.compile(
        r"\b([A-Z]{2,20})\b(?=(?:(?:['’]s)?[ \t]+[a-z][a-z-]*\b|"
        r",[ \t]+(?:a|an|the)[ \t]+[a-z]))"
    )
    for match in acronym_pattern.finditer(text):
        acronym = match.group(1)
        if (acronym.casefold(),) in allowed_technical_entities:
            continue
        if (acronym,) != expected_tokens and acronym not in technical_acronyms:
            return True

    return False


def _contains_unauthorized_detected_entity(
    report: ReportIR,
    *,
    context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> bool:
    primary_organization = _normalize_entity_authority(context.request.organization)
    allowed_person_names = {
        _normalize_entity_authority(context.request.name),
        *(
            _normalize_entity_authority(name)
            for name in context.allowed_person_names
            if name
        ),
    }
    allowed_technical_terms = {
        _normalize_entity_authority(term)
        for term in context.allowed_technical_terms
        if term
    }
    for visible_field in _iter_visible_values(report):
        for entity in entity_recognizer.recognize(visible_field):
            normalized = _normalize_entity_authority(entity.text)
            if not normalized:
                continue
            if entity.label == "PERSON":
                if normalized not in allowed_person_names:
                    return True
                continue
            if entity.label in {"ORG", "PRODUCT"} and normalized not in {
                primary_organization,
                *allowed_technical_terms,
            }:
                return True
    return False


def _normalize_entity_authority(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _organization_tokens(value: str) -> tuple[str, ...]:
    tokens: list[str] = []
    for token in re.findall(r"[A-Za-z][A-Za-z0-9&'.-]*", value):
        without_possessive = re.sub(r"['’]s$", "", token, flags=re.IGNORECASE)
        tokens.append(without_possessive.rstrip(".'’"))
    return tuple(tokens)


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
    "contains_source_attribution",
    "quantitative_tokens",
    "validation_context_from_frozen_inputs",
    "validate_personal_pronouns",
    "validate_report_ir",
    "validate_section",
    "validate_visible_text",
    "word_target_bounds",
]
