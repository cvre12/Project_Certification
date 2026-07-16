from __future__ import annotations

import re
import unicodedata
from collections.abc import Collection, Iterable, Mapping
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
        expected_model = section_model_for_id(section_name)
        if type(section) is not expected_model:
            _fail(
                "SECTION_TYPE_MISMATCH",
                f"{section_name!r} requires {expected_model.__name__}",
            )
        _validate_inputs(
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
        context_fact_ids.update(
            fact.fact_id for fact in validation_context.technical_facts.facts
        )
    unauthorized_ids = sorted(set(allowed_fact_ids) - context_fact_ids)
    if unauthorized_ids:
        _fail(
            "FACT_AUTHORITY_INVALID",
            f"allowed_fact_ids exceed frozen context: {unauthorized_ids}",
        )
    context_claims = list(validation_context.allowed_quantitative_claims)
    if validation_context.technical_facts is not None:
        context_claims.extend(
            fact.statement for fact in validation_context.technical_facts.facts
        )
    context_tokens = {
        token for claim in context_claims for token in quantitative_tokens(claim)
    }
    supplied_tokens = {
        token
        for claim in allowed_quantitative_claims
        for token in quantitative_tokens(claim)
    }
    unauthorized_quantities = sorted(supplied_tokens - context_tokens)
    if unauthorized_quantities:
        _fail(
            "QUANTITY_AUTHORITY_INVALID",
            f"allowed quantities exceed frozen context: {unauthorized_quantities}",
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
    if original_text.count(primary_organization) != replacement_text.count(
        primary_organization
    ):
        _fail(
            "ORGANIZATION_NAME_CHANGED",
            "the exact primary organization occurrences must be preserved",
        )
    _validate_detected_entities(
        replacement,
        primary_organization=primary_organization,
        validation_context=validation_context,
        entity_recognizer=entity_recognizer,
    )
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
    for visible_text in _visible_strings(section):
        for entity in entity_recognizer.recognize(visible_text):
            if entity.label in {"ORG", "PRODUCT"} and _normalize_authority(
                entity.text
            ) not in allowed_entities:
                _fail(
                    "ORGANIZATION_NAME_CHANGED",
                    f"unauthorized organization or product: {entity.text!r}",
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
                "replacement contains frozen source metadata",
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
                "replacement contains source or publication metadata",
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
