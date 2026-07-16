from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ValidationError

from project_report.nlp.entities import EntityRecognizer
from project_report.prompts.composer import compose_prompt_spec
from project_report.prompts.models import PromptSpec
from project_report.report.generate import (
    ModelClient,
    invoke_model_client,
    parse_model_object,
    section_model_for_id,
    validate_schema_object_shape,
)
from project_report.report.json_schema import JSONSchemaValidationError
from project_report.report.models import BaseSection
from project_report.report.validate import (
    ReportValidationContext,
    collect_visible_text,
    contains_source_attribution,
    is_numeric_quantity_sign,
    quantitative_tokens,
    validate_section,
)
from project_report.writing_strategy.models import WritingStrategy


class SectionHumanizationError(ValueError):
    """Raised when a Humanizer candidate violates any frozen section lock."""


_MODEL_VISIBLE_KEYS = frozenset(
    {
        "section",
        "schema",
        "selected_language",
        "primary_organization",
        "allowed_fact_ids",
        "allowed_quantitative_claims",
        "word_target",
        "pronoun_policy",
    }
)
_PRONOUN_POLICY = (
    "Forbid first-person, second-person, and third-person personal, possessive, "
    "and reflexive pronouns."
)
_IGNORABLE_ARTICLES = frozenset({"a", "an", "the"})
_HUMANIZER_STYLE_FILLERS = frozenset(
    {
        "actually",
        "additionally",
        "clearly",
        "notably",
    }
)
_QUOTE_OPEN_TO_CLOSE = {
    "“": "”",
    "‘": "’",
    "«": "»",
    "‹": "›",
    "„": "‟",
    "‚": "‛",
    "「": "」",
    "『": "』",
    "〈": "〉",
    "《": "》",
}
_SYMMETRIC_QUOTES = frozenset({"\"", "'", "`", "＂", "＇"})
_SINGLE_QUOTE_OPENINGS = frozenset({"'", "‘", "‹", "‚", "`", "＇"})
_SUPPORTED_QUOTES = frozenset(
    {
        *_QUOTE_OPEN_TO_CLOSE,
        *_QUOTE_OPEN_TO_CLOSE.values(),
        *_SYMMETRIC_QUOTES,
    }
)


@dataclass(frozen=True, slots=True)
class _SurfaceToken:
    value: str
    start: int
    end: int
    lexical: bool
    kind: str
_HUMANIZER_SPEC = PromptSpec(
    prompt_id="report.humanizer.section.v1",
    source_nodes=(),
    required_inputs=tuple(sorted(_MODEL_VISIBLE_KEYS)),
    common_policy_files=(
        "common/humanizer-policy.xml",
        "humanizer/section-system.xml",
    ),
    task_file="humanizer/section-user.xml",
    output_schema_file="schemas/conclusion.schema.json",
)
_UNSTRATEGIZED_VALIDATION = WritingStrategy(
    strategy_id="humanizer_unstrategized_section",
    source_node="project-humanizer-override",
    source_index=1,
    prompt_instruction="Preserve the complete unstrategized section structure.",
    table_mode="forbidden",
    table_count=0,
    numbering_mode="forbidden",
    structure_family="continuous_flow",
)


def humanize_section(
    section_name: str,
    section: BaseSection,
    *,
    schema: Mapping[str, object],
    selected_language: Literal["English"],
    primary_organization: str,
    allowed_fact_ids: Collection[str],
    allowed_quantitative_claims: Collection[str],
    word_target: int,
    model_client: ModelClient,
    validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> BaseSection:
    """Return one fully revalidated English section replacement candidate."""

    try:
        try:
            expected_model = section_model_for_id(section_name)
        except ValueError as exc:
            _fail("SECTION_NAME_INVALID", str(exc), cause=exc)
        if type(section) is not expected_model:
            _fail(
                "SECTION_TYPE_MISMATCH",
                f"{section_name!r} requires {expected_model.__name__}",
            )
        _validate_inputs(
            section=section,
            selected_language=selected_language,
            primary_organization=primary_organization,
            allowed_fact_ids=allowed_fact_ids,
            allowed_quantitative_claims=allowed_quantitative_claims,
            word_target=word_target,
            validation_context=validation_context,
        )

        allowed_ids = tuple(sorted(set(allowed_fact_ids)))
        allowed_claims = tuple(sorted(set(allowed_quantitative_claims)))
        payload: dict[str, object] = {
            "section": section.model_dump(mode="json"),
            "schema": dict(schema),
            "selected_language": selected_language,
            "primary_organization": primary_organization,
            "allowed_fact_ids": list(allowed_ids),
            "allowed_quantitative_claims": list(allowed_claims),
            "word_target": word_target,
            "pronoun_policy": _PRONOUN_POLICY,
        }
        if frozenset(payload) != _MODEL_VISIBLE_KEYS:
            raise AssertionError("humanizer payload contract changed")

        prompt = compose_prompt_spec(
            _HUMANIZER_SPEC,
            payload,
            response_schema=schema,
        )
        try:
            response = invoke_model_client(model_client, prompt)
        except Exception as exc:
            _fail("MODEL_INVOCATION_FAILED", str(exc), cause=exc)
        try:
            replacement_payload = parse_model_object(response)
        except Exception as exc:
            _fail("MODEL_RESPONSE_INVALID", str(exc), cause=exc)
        try:
            validate_schema_object_shape(replacement_payload, schema)
        except JSONSchemaValidationError as exc:
            _fail("JSON_SCHEMA_INVALID", str(exc), cause=exc)
        try:
            replacement = expected_model.model_validate(replacement_payload)
        except ValidationError as exc:
            _fail("SECTION_MODEL_INVALID", str(exc), cause=exc)

        _validate_replacement(
            section_name=section_name,
            original=section,
            replacement=replacement,
            primary_organization=primary_organization,
            allowed_fact_ids=allowed_ids,
            allowed_quantitative_claims=allowed_claims,
            word_target=word_target,
            validation_context=validation_context,
            entity_recognizer=entity_recognizer,
        )
        return replacement
    except SectionHumanizationError:
        raise
    except Exception as exc:
        _fail("HUMANIZATION_FAILED", str(exc), cause=exc)


def _validate_inputs(
    *,
    section: BaseSection,
    selected_language: object,
    primary_organization: str,
    allowed_fact_ids: Collection[str],
    allowed_quantitative_claims: Collection[str],
    word_target: int,
    validation_context: ReportValidationContext,
) -> None:
    if selected_language != "English":
        _fail("LANGUAGE_NOT_SUPPORTED", "selected_language must be English")
    if primary_organization != validation_context.request.organization:
        _fail(
            "ORGANIZATION_NAME_CHANGED",
            "primary_organization must match the frozen request exactly",
        )
    if validation_context.request.output_language != "English":
        _fail("LANGUAGE_NOT_SUPPORTED", "frozen output language must be English")
    if isinstance(word_target, bool) or not isinstance(word_target, int) or word_target < 0:
        _fail("WORD_TARGET_INVALID", "word_target must be a non-negative integer")
    if any(not isinstance(fact_id, str) for fact_id in allowed_fact_ids):
        _fail("FACT_AUTHORITY_INVALID", "allowed_fact_ids must contain strings")
    if any(not isinstance(claim, str) for claim in allowed_quantitative_claims):
        _fail(
            "QUANTITY_AUTHORITY_INVALID",
            "allowed_quantitative_claims must contain strings",
        )
    context_fact_ids = set(validation_context.allowed_fact_ids)
    if validation_context.technical_facts is not None:
        derived_fact_ids = {
            fact.fact_id for fact in validation_context.technical_facts.facts
        }
        if derived_fact_ids != context_fact_ids:
            _fail(
                "FACT_AUTHORITY_MISMATCH",
                "frozen fact IDs disagree with technical-fact authority",
            )
    unauthorized_ids = sorted(set(allowed_fact_ids) - context_fact_ids)
    if unauthorized_ids:
        _fail(
            "FACT_AUTHORITY_INVALID",
            f"allowed_fact_ids exceed frozen context: {unauthorized_ids}",
        )
    original_ids = set(section.used_fact_ids)
    invalid_context_ids = sorted(original_ids - context_fact_ids)
    if invalid_context_ids:
        _fail(
            "FACT_ID_NOT_ALLOWED",
            f"original section uses fact IDs outside frozen context: {invalid_context_ids}",
        )
    invalid_caller_ids = sorted(original_ids - set(allowed_fact_ids))
    if invalid_caller_ids:
        _fail(
            "FACT_ID_NOT_ALLOWED",
            f"original section uses fact IDs outside caller subset: {invalid_caller_ids}",
        )
    context_quantity_entries = {
        _normalize_authority(claim)
        for claim in validation_context.allowed_quantitative_claims
    }
    if validation_context.technical_facts is not None:
        derived_quantity_entries = {
            _normalize_authority(token)
            for fact in validation_context.technical_facts.facts
            for token in quantitative_tokens(fact.statement)
        }
        if derived_quantity_entries != context_quantity_entries:
            _fail(
                "QUANTITY_AUTHORITY_MISMATCH",
                "frozen quantitative claims disagree with technical-fact authority",
            )
    supplied_entries = {
        _normalize_authority(claim) for claim in allowed_quantitative_claims
    }
    unauthorized_quantities = sorted(supplied_entries - context_quantity_entries)
    if unauthorized_quantities:
        _fail(
            "QUANTITY_AUTHORITY_INVALID",
            "allowed quantitative claims must exactly match frozen canonical entries: "
            f"{unauthorized_quantities}",
        )
    original_text = collect_visible_text(section)
    _validate_no_forbidden_dash(original_text)
    for visible_text in _visible_strings(section):
        _punctuation_signature(visible_text)
    _validate_no_source_attribution(original_text)
    _validate_no_source_metadata(original_text)
    _validate_no_prohibited_source_fragments(
        original_text,
        validation_context,
    )
    original_quantities = {
        _normalize_authority(token)
        for token in quantitative_tokens(original_text)
    }
    invalid_context_quantities = sorted(
        original_quantities - context_quantity_entries
    )
    if invalid_context_quantities:
        _fail(
            "QUANTIFICATION_NOT_ALLOWED",
            "original section contains quantities outside frozen context: "
            f"{invalid_context_quantities}",
        )
    invalid_caller_quantities = sorted(original_quantities - supplied_entries)
    if invalid_caller_quantities:
        _fail(
            "QUANTIFICATION_NOT_ALLOWED",
            "original section contains quantities outside caller subset: "
            f"{invalid_caller_quantities}",
        )


def _validate_replacement(
    *,
    section_name: str,
    original: BaseSection,
    replacement: BaseSection,
    primary_organization: str,
    allowed_fact_ids: Collection[str],
    allowed_quantitative_claims: Collection[str],
    word_target: int,
    validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    if type(replacement) is not type(original):
        _fail("SECTION_TYPE_MISMATCH", "replacement changed the section model")
    _validate_structure(original, replacement)
    if replacement.used_fact_ids != original.used_fact_ids:
        _fail("FACT_IDS_CHANGED", "used_fact_ids must remain exactly unchanged")
    if not set(replacement.used_fact_ids).issubset(set(allowed_fact_ids)):
        _fail("FACT_ID_NOT_ALLOWED", "section uses a fact ID outside the allowlist")

    original_text = collect_visible_text(original)
    replacement_text = collect_visible_text(replacement)
    _validate_no_forbidden_dash(replacement_text)
    _validate_primary_organization_mentions(
        original_text,
        replacement_text,
        primary_organization,
    )
    _validate_detected_entities(
        replacement,
        primary_organization=primary_organization,
        validation_context=validation_context,
        entity_recognizer=entity_recognizer,
    )
    _validate_no_source_attribution(replacement_text)
    _validate_no_source_metadata(replacement_text)
    _validate_no_prohibited_source_fragments(
        replacement_text,
        validation_context,
    )

    validation = validate_section(
        replacement,
        _strategy_for_section(section_name, validation_context),
        word_target,
        language_exemptions=(
            validation_context.request.name,
            primary_organization,
            *validation_context.allowed_language_exemptions,
            *validation_context.allowed_person_names,
            *validation_context.allowed_technical_terms,
        ),
    )
    hard_validation_codes = tuple(
        code
        for code in validation.error_codes
        if code not in {"WORD_COUNT_HIGH", "WORD_COUNT_LOW"}
    )
    if hard_validation_codes:
        _fail(
            hard_validation_codes[0],
            f"candidate failed authoritative section validation: {list(validation.error_codes)}",
        )

    _validate_fact_content_anchors(original, replacement)

    original_quantities = quantitative_tokens(original_text)
    replacement_quantities = quantitative_tokens(replacement_text)
    if replacement_quantities != original_quantities:
        _fail(
            "QUANTITIES_CHANGED",
            "all quantities and their order must remain exactly unchanged",
        )
    allowed_tokens = {
        token
        for claim in allowed_quantitative_claims
        for token in quantitative_tokens(claim)
    }
    if any(quantity not in allowed_tokens for quantity in replacement_quantities):
        _fail(
            "QUANTIFICATION_NOT_ALLOWED",
            "replacement contains a quantity outside the supplied authority",
        )
    if not validation.is_valid:
        _fail(
            validation.error_codes[0],
            f"candidate failed authoritative section validation: {list(validation.error_codes)}",
        )


def _strategy_for_section(
    section_name: str,
    context: ReportValidationContext,
) -> WritingStrategy:
    if section_name == "background_goals":
        return context.strategies.goal_presentation
    if section_name == "technical_solution":
        return context.strategies.technical_solution
    if section_name == "outcomes":
        return context.strategies.outcomes
    return _UNSTRATEGIZED_VALIDATION


def _validate_structure(original: BaseSection, replacement: BaseSection) -> None:
    if replacement.section_title != original.section_title:
        _fail("SECTION_STRUCTURE_CHANGED", "section_title must remain unchanged")
    if getattr(replacement, "document_title", None) != getattr(
        original, "document_title", None
    ):
        _fail("SECTION_STRUCTURE_CHANGED", "document_title must remain unchanged")
    for field_name in ("paragraphs", "numbered_items", "goals", "modules", "outcomes"):
        if len(getattr(replacement, field_name, ())) != len(
            getattr(original, field_name, ())
        ):
            _fail(
                "SECTION_STRUCTURE_CHANGED",
                f"{field_name} item count must remain unchanged",
            )
    original_table = getattr(original, "table", None)
    replacement_table = getattr(replacement, "table", None)
    if (original_table is None) != (replacement_table is None):
        _fail("SECTION_STRUCTURE_CHANGED", "table presence must remain unchanged")
    if original_table is not None and replacement_table is not None:
        if replacement_table.headers != original_table.headers:
            _fail("SECTION_STRUCTURE_CHANGED", "table headers must remain unchanged")
        original_shape = tuple(len(row) for row in original_table.rows)
        replacement_shape = tuple(len(row) for row in replacement_table.rows)
        if replacement_shape != original_shape:
            _fail("SECTION_STRUCTURE_CHANGED", "table row structure must remain unchanged")


def _validate_fact_content_anchors(
    original: BaseSection,
    replacement: BaseSection,
) -> None:
    original_values = tuple(_visible_strings(original))
    replacement_values = tuple(_visible_strings(replacement))
    if len(original_values) != len(replacement_values):
        _fail(
            "SECTION_STRUCTURE_CHANGED",
            "visible string boundaries must remain aligned",
        )
    for index, (original_text, replacement_text) in enumerate(
        zip(original_values, replacement_values, strict=True)
    ):
        _validate_style_filler_subset(original_text, replacement_text, index)
        _validate_punctuation_signature(original_text, replacement_text, index)
        if _fact_signature(replacement_text) != _fact_signature(original_text):
            _fail(
                "FACT_CONTENT_CHANGED",
                f"visible string {index} changed factual lexical anchors",
            )


def _validate_style_filler_subset(
    original_text: str,
    replacement_text: str,
    visible_index: int,
) -> None:
    original = Counter(_style_filler_signatures(original_text))
    replacement = Counter(_style_filler_signatures(replacement_text))
    if any(count > original[signature] for signature, count in replacement.items()):
        _fail(
            "STYLE_FILLER_ADDED",
            f"visible string {visible_index} added or moved a style filler",
        )


def _style_filler_signatures(
    text: str,
) -> tuple[tuple[str, int, str, str, str, str], ...]:
    tokens = _surface_tokens(text)
    signatures: list[tuple[str, int, str, str, str, str]] = []
    for index, token in enumerate(tokens):
        if not token.lexical or token.value not in _HUMANIZER_STYLE_FILLERS:
            continue
        lexical_position = sum(
            1
            for previous in tokens[:index]
            if previous.lexical
            and previous.value not in _HUMANIZER_STYLE_FILLERS
        )
        left_lexical = _nearest_lexical(tokens, index, step=-1)
        right_lexical = _nearest_lexical(tokens, index, step=1)
        left_surface = tokens[index - 1].value if index else "<START>"
        right_surface = (
            tokens[index + 1].value if index + 1 < len(tokens) else "<END>"
        )
        signatures.append(
            (
                token.value,
                lexical_position,
                left_lexical,
                right_lexical,
                left_surface,
                right_surface,
            )
        )
    return tuple(signatures)


def _nearest_lexical(
    tokens: tuple[_SurfaceToken, ...],
    index: int,
    *,
    step: int,
) -> str:
    cursor = index + step
    while 0 <= cursor < len(tokens):
        candidate = tokens[cursor]
        if candidate.lexical and candidate.value not in _HUMANIZER_STYLE_FILLERS:
            return candidate.value
        cursor += step
    return "<START>" if step < 0 else "<END>"


def _validate_punctuation_signature(
    original_text: str,
    replacement_text: str,
    visible_index: int,
) -> None:
    if _punctuation_signature(replacement_text) != _punctuation_signature(
        original_text
    ):
        _fail(
            "PUNCTUATION_CHANGED",
            f"visible string {visible_index} changed sentence mode or punctuation attachment",
        )


def _punctuation_signature(
    text: str,
) -> tuple[str, tuple[tuple[str, int, str, str, str], ...]]:
    tokens = _tokens_without_fillers_and_attached_commas(text)
    quote_roles = _quote_roles(tokens)
    terminal = ""
    if tokens and not tokens[-1].lexical and tokens[-1].value in {".", "?", "!"}:
        terminal = tokens[-1].value
        tokens = tokens[:-1]
    events: list[tuple[str, int, str, str, str]] = []
    for index, token in enumerate(tokens):
        if token.lexical or token.kind not in {
            "possessive",
            "quote",
            "structural",
        }:
            continue
        lexical_position = sum(1 for previous in tokens[:index] if previous.lexical)
        events.append(
            (
                token.value,
                lexical_position,
                _nearest_lexical(tokens, index, step=-1),
                _nearest_lexical(tokens, index, step=1),
                quote_roles.get(
                    index,
                    "possessive" if token.kind == "possessive" else "",
                ),
            )
        )
    return terminal, tuple(events)


def _tokens_without_fillers_and_attached_commas(
    text: str,
) -> tuple[_SurfaceToken, ...]:
    tokens = _surface_tokens(text)
    removed: set[int] = set()
    for index, token in enumerate(tokens):
        if not token.lexical or token.value not in _HUMANIZER_STYLE_FILLERS:
            continue
        removed.add(index)
        next_index = index + 1
        if (
            next_index < len(tokens)
            and tokens[next_index].value == ","
            and text[token.end : tokens[next_index].start] == ""
        ):
            removed.add(next_index)
    return tuple(token for index, token in enumerate(tokens) if index not in removed)


def _surface_tokens(text: str) -> tuple[_SurfaceToken, ...]:
    tokens: list[_SurfaceToken] = []
    quote_stack: list[str] = []
    index = 0
    while index < len(text):
        character = text[index]
        if _is_surface_word_character(character):
            start = index
            index = _consume_surface_word(text, index)
            while index < len(text):
                if (
                    text[index] in {"'", "’"}
                    and index + 1 < len(text)
                    and _is_surface_word_character(text[index + 1])
                ):
                    index = _consume_surface_word(text, index + 1)
                    continue
                if (
                    text[index] == "-"
                    and index + 1 < len(text)
                    and _is_surface_word_character(text[index - 1])
                    and _is_surface_word_character(text[index + 1])
                ):
                    index = _consume_surface_word(text, index + 1)
                    continue
                break
            raw = text[start:index]
            tokens.append(
                _SurfaceToken(
                    value=unicodedata.normalize("NFKC", raw).casefold(),
                    start=start,
                    end=index,
                    lexical=True,
                    kind="lexical",
                )
            )
            continue
        if (
            character in {"'", "’"}
            and not _has_compatible_single_quote_opening(
                quote_stack,
                character,
            )
            and _is_plural_possessive_marker(
                text,
                index,
                quote_stack,
            )
        ):
            tokens.append(
                _SurfaceToken(
                    value=character,
                    start=index,
                    end=index + 1,
                    lexical=False,
                    kind="possessive",
                )
            )
            index += 1
            continue
        if character == "-":
            run_end = index + 1
            while run_end < len(text) and text[run_end] == "-":
                run_end += 1
            raw = text[index:run_end]
            kind = "dash"
            if len(raw) == 1 and _is_numeric_hyphen_sign(text, index):
                kind = "numeric_sign"
            tokens.append(
                _SurfaceToken(
                    value=raw,
                    start=index,
                    end=run_end,
                    lexical=False,
                    kind=kind,
                )
            )
            index = run_end
            continue
        if unicodedata.category(character) == "Pd":
            tokens.append(
                _SurfaceToken(
                    value=character,
                    start=index,
                    end=index + 1,
                    lexical=False,
                    kind="dash",
                )
            )
            index += 1
            continue
        quote_kind = _quote_surface_kind(character)
        if quote_kind is not None:
            tokens.append(
                _SurfaceToken(
                    value=character,
                    start=index,
                    end=index + 1,
                    lexical=False,
                    kind=quote_kind,
                )
            )
            if quote_kind == "quote":
                _advance_quote_stack(quote_stack, character)
            index += 1
            continue
        if unicodedata.category(character)[:1] in {"P", "S"}:
            tokens.append(
                _SurfaceToken(
                    value=character,
                    start=index,
                    end=index + 1,
                    lexical=False,
                    kind="structural",
                )
            )
        index += 1
    return tuple(tokens)


def _is_surface_word_character(character: str) -> bool:
    return character != "_" and (character.isalpha() or character.isdecimal())


def _consume_surface_word(text: str, index: int) -> int:
    while index < len(text) and _is_surface_word_character(text[index]):
        index += 1
    return index


def _is_plural_possessive_marker(
    text: str,
    index: int,
    quote_stack: list[str],
) -> bool:
    if index == 0 or not _is_surface_word_character(text[index - 1]):
        return False
    word_start = index - 1
    while word_start > 0 and _is_surface_word_character(text[word_start - 1]):
        word_start -= 1
    if not text[word_start:index].casefold().endswith("s"):
        return False
    next_index = index + 1
    while next_index < len(text) and text[next_index].isspace():
        next_index += 1
    if next_index == len(text):
        return True
    next_surface = text[next_index]
    if _is_surface_word_character(next_surface) or next_surface in {
        ".",
        "?",
        "!",
        ",",
        ";",
        ":",
        ")",
        "]",
        "}",
    }:
        return True
    return (
        bool(quote_stack)
        and quote_stack[-1] not in _SINGLE_QUOTE_OPENINGS
        and _quote_can_close(quote_stack[-1], next_surface)
    )


def _has_compatible_single_quote_opening(
    quote_stack: list[str],
    closing: str,
) -> bool:
    return bool(quote_stack) and _quote_can_close(quote_stack[-1], closing)


def _advance_quote_stack(quote_stack: list[str], value: str) -> None:
    if value in _QUOTE_OPEN_TO_CLOSE:
        quote_stack.append(value)
        return
    if value in _QUOTE_OPEN_TO_CLOSE.values():
        if quote_stack and _quote_can_close(quote_stack[-1], value):
            quote_stack.pop()
        return
    if value in _SYMMETRIC_QUOTES:
        if quote_stack and quote_stack[-1] == value:
            quote_stack.pop()
        else:
            quote_stack.append(value)


def _quote_surface_kind(character: str) -> str | None:
    if character in _SUPPORTED_QUOTES:
        return "quote"
    normalized = unicodedata.normalize("NFKC", character)
    category = unicodedata.category(character)
    name = unicodedata.name(character, "")
    if (
        normalized in {"\"", "'"}
        or category in {"Pi", "Pf"}
        or "QUOTATION MARK" in name
        or "APOSTROPHE" in name
        or "GUILLEMET" in name
        or "GRAVE ACCENT" in name
    ):
        return "unsupported_quote"
    return None


def _quote_can_close(opening: str, closing: str) -> bool:
    if opening in _SYMMETRIC_QUOTES:
        return opening == closing
    return _QUOTE_OPEN_TO_CLOSE.get(opening) == closing


def _quote_roles(tokens: tuple[_SurfaceToken, ...]) -> dict[int, str]:
    closing_to_opening = {
        closing: opening for opening, closing in _QUOTE_OPEN_TO_CLOSE.items()
    }
    stack: list[tuple[str, int]] = []
    roles: dict[int, str] = {}
    for index, token in enumerate(tokens):
        if token.kind == "unsupported_quote":
            _fail(
                "PUNCTUATION_CHANGED",
                f"section text contains unsupported quote-like character: {token.value!r}",
            )
        if token.kind != "quote":
            continue
        value = token.value
        if value in _QUOTE_OPEN_TO_CLOSE:
            roles[index] = f"open:{len(stack)}"
            stack.append((value, index))
        elif value in closing_to_opening:
            expected = closing_to_opening[value]
            if not stack or stack[-1][0] != expected:
                _fail("PUNCTUATION_CHANGED", "section text contains unpaired quotes")
            opening, _ = stack.pop()
            roles[index] = f"close:{len(stack)}"
            if _QUOTE_OPEN_TO_CLOSE[opening] != value:
                _fail("PUNCTUATION_CHANGED", "section text changes quote pairing")
        elif value in _SYMMETRIC_QUOTES:
            if stack and stack[-1][0] == value:
                stack.pop()
                roles[index] = f"close:{len(stack)}"
            else:
                roles[index] = f"open:{len(stack)}"
                stack.append((value, index))
    if stack:
        _fail("PUNCTUATION_CHANGED", "section text contains unpaired quotes")
    return roles


def _validate_no_forbidden_dash(text: str) -> None:
    index = 0
    while index < len(text):
        character = text[index]
        if character == "-":
            run_end = index + 1
            while run_end < len(text) and text[run_end] == "-":
                run_end += 1
            if run_end - index >= 2:
                _fail(
                    "DASH_FORBIDDEN",
                    "section text contains an ASCII double-hyphen dash sequence",
                )
            if not _is_word_internal_hyphen(text, index) and not _is_numeric_hyphen_sign(
                text, index
            ):
                _fail(
                    "DASH_FORBIDDEN",
                    "section text contains a non-compound ASCII hyphen",
                )
            index = run_end
            continue
        if unicodedata.category(character) == "Pd":
            _fail(
                "DASH_FORBIDDEN",
                "section text contains Unicode dash punctuation",
            )
        index += 1


def _is_word_internal_hyphen(text: str, index: int) -> bool:
    return (
        index > 0
        and index + 1 < len(text)
        and _is_surface_word_character(text[index - 1])
        and _is_surface_word_character(text[index + 1])
    )


def _is_numeric_hyphen_sign(text: str, index: int) -> bool:
    return is_numeric_quantity_sign(text, index)


def _fact_signature(text: str) -> tuple[str, ...]:
    tokens = tuple(
        token
        for token in _lexical_tokens(text)
        if token not in _HUMANIZER_STYLE_FILLERS
    )
    canonical = _canonical_validation_signature(tokens)
    if canonical is not None:
        return canonical
    return tuple(
        token
        for token in tokens
        if not token.isdecimal() and token not in _IGNORABLE_ARTICLES
    )


def _canonical_validation_signature(
    tokens: tuple[str, ...],
) -> tuple[str, ...] | None:
    for relation_tokens in (("validates",), ("performs", "validation", "of")):
        relation_start = _find_exact_subsequence(tokens, relation_tokens)
        if relation_start is None:
            continue
        subject = tokens[:relation_start]
        object_ = tokens[relation_start + len(relation_tokens) :]
        subject_anchor = _strict_single_noun_anchor(subject)
        object_anchor = _strict_single_noun_anchor(object_)
        if subject_anchor is not None and object_anchor is not None:
            return (subject_anchor, "validates", object_anchor)
    return None


def _find_exact_subsequence(
    tokens: tuple[str, ...],
    subsequence: tuple[str, ...],
) -> int | None:
    matches = tuple(
        index
        for index in range(len(tokens) - len(subsequence) + 1)
        if tokens[index : index + len(subsequence)] == subsequence
    )
    if len(matches) != 1:
        return None
    return matches[0]


def _strict_single_noun_anchor(tokens: tuple[str, ...]) -> str | None:
    if len(tokens) == 1 and tokens[0] not in _IGNORABLE_ARTICLES:
        return None if tokens[0].isdecimal() else tokens[0]
    if (
        len(tokens) == 2
        and tokens[0] in _IGNORABLE_ARTICLES
        and tokens[1] not in _IGNORABLE_ARTICLES
        and not tokens[1].isdecimal()
    ):
        return tokens[1]
    return None


def _lexical_tokens(text: str) -> tuple[str, ...]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return tuple(
        token
        for token in re.findall(r"[^\W_]+(?:['’][^\W_]+)?", normalized)
    )


def _validate_detected_entities(
    section: BaseSection,
    *,
    primary_organization: str,
    validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    allowed_entities = {
        _normalize_authority(primary_organization),
        *(
            _normalize_authority(term)
            for term in validation_context.allowed_technical_terms
            if term
        ),
    }
    allowed_persons = {
        _normalize_authority(validation_context.request.name),
        *(
            _normalize_authority(name)
            for name in validation_context.allowed_person_names
            if name
        ),
    }
    for visible_text in _visible_strings(section):
        try:
            entities = entity_recognizer.recognize(visible_text)
        except Exception as exc:
            _fail("ENTITY_RECOGNITION_FAILED", str(exc), cause=exc)
        for entity in entities:
            normalized = _normalize_authority(entity.text)
            if entity.label == "PERSON" and normalized not in allowed_persons:
                _fail(
                    "PERSON_NAME_CHANGED",
                    f"unauthorized person: {entity.text!r}",
                )
            if entity.label in {"ORG", "PRODUCT"} and normalized not in allowed_entities:
                _fail(
                    "ORGANIZATION_NAME_CHANGED",
                    f"unauthorized organization or product: {entity.text!r}",
                )


def _validate_primary_organization_mentions(
    original_text: str,
    replacement_text: str,
    primary_organization: str,
) -> None:
    original_mentions = _normalized_equivalent_mentions(
        original_text,
        primary_organization,
    )
    replacement_mentions = _normalized_equivalent_mentions(
        replacement_text,
        primary_organization,
    )
    if len(replacement_mentions) != len(original_mentions):
        _fail(
            "ORGANIZATION_NAME_CHANGED",
            "normalized primary-organization mention count must remain unchanged",
        )
    invalid_surfaces = tuple(
        surface for surface in replacement_mentions if surface != primary_organization
    )
    if invalid_surfaces:
        _fail(
            "ORGANIZATION_NAME_CHANGED",
            f"primary organization must use its exact frozen surface: {invalid_surfaces}",
        )


def _normalized_equivalent_mentions(text: str, authority: str) -> tuple[str, ...]:
    normalized_text, source_indices = _nfkc_casefold_with_source_indices(text)
    normalized_authority = _normalize_authority(authority)
    if not normalized_authority:
        return ()
    authority_pattern = r"\s+".join(
        re.escape(token) for token in normalized_authority.split()
    )
    pattern = re.compile(rf"(?<!\w){authority_pattern}(?!\w)")
    mentions: list[str] = []
    for match in pattern.finditer(normalized_text):
        if match.end() <= match.start():
            continue
        source_start = source_indices[match.start()]
        source_end = source_indices[match.end() - 1] + 1
        mentions.append(text[source_start:source_end])
    return tuple(mentions)


def _nfkc_casefold_with_source_indices(text: str) -> tuple[str, tuple[int, ...]]:
    normalized_parts: list[str] = []
    source_indices: list[int] = []
    for index, character in enumerate(text):
        normalized = unicodedata.normalize("NFKC", character).casefold()
        normalized_parts.append(normalized)
        source_indices.extend(index for _ in normalized)
    return "".join(normalized_parts), tuple(source_indices)


def _validate_no_source_attribution(replacement_text: str) -> None:
    if contains_source_attribution(replacement_text):
        _fail(
            "SOURCE_ATTRIBUTION_FORBIDDEN",
            "section text contains deterministic source-attribution language",
        )


def _validate_no_prohibited_source_fragments(
    replacement_text: str,
    context: ReportValidationContext,
) -> None:
    replacement_normalized = _normalize_fragment(replacement_text)
    for fragment in _prohibited_source_fragments(context):
        normalized = _normalize_fragment(fragment)
        if not normalized:
            continue
        is_present = f" {normalized} " in f" {replacement_normalized} "
        if is_present:
            _fail(
                "PROHIBITED_SOURCE_CONTENT",
                "section text contains frozen source metadata",
            )


def _validate_no_source_metadata(replacement_text: str) -> None:
    source_metadata_patterns = (
        re.compile(r"\bdoi\s*:?\s*10\.\d{4,9}/\S+", re.IGNORECASE),
        re.compile(r"\b(?:isbn|issn)\s*:?\s*[0-9Xx-]+\b", re.IGNORECASE),
        re.compile(r"\b(?:et\s+al\.|references?|bibliography)\b", re.IGNORECASE),
    )
    for pattern in source_metadata_patterns:
        if pattern.search(replacement_text):
            _fail(
                "PUBLICATION_METADATA_FORBIDDEN",
                "section text contains source or publication metadata",
            )


def _prohibited_source_fragments(
    context: ReportValidationContext,
) -> tuple[str, ...]:
    fragments = list(context.forbidden_source_fragments)
    prohibited = (
        context.technical_facts.prohibited
        if context.technical_facts is not None
        else None
    )
    if prohibited is not None:
        for value in (
            prohibited.paper_title,
            prohibited.doi,
        ):
            if value:
                fragments.append(value)
        for field_name in (
            "authors",
            "affiliations",
            "organizations",
            "publication_details",
            "dates",
            "references_citations",
            "patents_ip_identifiers",
            "formulas_equations",
            "figure_table_content_captions",
        ):
            fragments.extend(getattr(prohibited, field_name))
    return tuple(fragments)


def _visible_strings(value: object, *, field_name: str | None = None) -> Iterable[str]:
    if field_name == "used_fact_ids":
        return
    if isinstance(value, str):
        yield value
    elif isinstance(value, BaseModel):
        for name in value.__class__.model_fields:
            yield from _visible_strings(getattr(value, name), field_name=name)
    elif isinstance(value, Mapping):
        for name, nested in value.items():
            yield from _visible_strings(nested, field_name=str(name))
    elif isinstance(value, (tuple, list, set, frozenset)):
        for nested in value:
            yield from _visible_strings(nested, field_name=field_name)


def _normalize_authority(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _normalize_fragment(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.sub(r"[^\w]+", " ", normalized).replace("_", " ").split())


def _fail(
    code: str,
    message: str,
    *,
    cause: BaseException | None = None,
) -> None:
    error = SectionHumanizationError(f"{code}: {message}")
    if cause is None:
        raise error
    raise error from cause


__all__ = ["SectionHumanizationError", "humanize_section"]
