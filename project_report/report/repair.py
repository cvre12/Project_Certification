from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from types import MappingProxyType
from typing import Any

from project_report.paper.models import ComposedPrompt
from project_report.prompts.composer import compose_prompt_spec
from project_report.prompts.models import PromptSpec
from project_report.report.generate import (
    invoke_model_client,
    parse_model_object,
    validate_schema_object_shape,
)
from project_report.report.models import BaseSection
from project_report.report.validate import (
    ValidationIssue,
    collect_visible_text,
    quantitative_tokens,
    validate_section,
)
from project_report.writing_strategy.models import WritingStrategy


class FrozenArtifactChangedError(RuntimeError):
    """Raised when targeted repair changes a hash outside the failing section."""


class SectionRepairValidationError(ValueError):
    """Raised when a replacement section still violates its frozen contract."""


_REPAIR_INPUT_KEYS = frozenset(
    {
        "failing_section",
        "schema",
        "allowed_fact_ids",
        "frozen_strategy",
        "word_target",
        "validation_errors",
    }
)

_SCHEMA_FILES: Mapping[str, str] = {
    "ExecutiveSummarySection": "schemas/title-summary.schema.json",
    "BackgroundGoalsSection": "schemas/background-goals.schema.json",
    "TechnicalSolutionSection": "schemas/technical-solution.schema.json",
    "OutcomesSection": "schemas/outcomes-impact.schema.json",
    "ConclusionSection": "schemas/conclusion.schema.json",
}


def _repair_spec(section_name: str, schema_file: str) -> PromptSpec:
    return PromptSpec(
        prompt_id=f"report.repair.{section_name}.v1",
        source_nodes=(),
        required_inputs=tuple(sorted(_REPAIR_INPUT_KEYS)),
        common_policy_files=(
            "common/output-contract.md",
            "common/fact-boundary.md",
            "common/no-dates.md",
            "repair/content-policy.md",
            "repair/json-output.md",
            "common/json-schema.md",
        ),
        task_file="repair/section.md",
        output_schema_file=schema_file,
    )


REPAIR_PROMPT_REGISTRY: Mapping[str, PromptSpec] = MappingProxyType(
    {
        section_name: _repair_spec(section_name, schema_file)
        for section_name, schema_file in _SCHEMA_FILES.items()
    }
)
_MAPPING_PROXY_TYPE = type(MappingProxyType({}))

_SECTION_LOCAL_REPAIR_CODES = frozenset(
    {
        "CHINESE_FORBIDDEN",
        "CITATION_FORBIDDEN",
        "DATE_FORBIDDEN",
        "FACT_ID_NOT_ALLOWED",
        "FIGURE_REFERENCE_FORBIDDEN",
        "FORMULA_FORBIDDEN",
        "NUMBERING_FORBIDDEN",
        "NUMBERING_REQUIRED",
        "NON_ENGLISH_SCRIPT_FORBIDDEN",
        "NON_ENGLISH_TEXT_FORBIDDEN",
        "PATENT_FORBIDDEN",
        "PERSONAL_PRONOUN_FORBIDDEN",
        "PUBLICATION_METADATA_FORBIDDEN",
        "QUANTIFICATION_NOT_ALLOWED",
        "SOURCE_ATTRIBUTION_FORBIDDEN",
        "SOURCE_TABLE_REFERENCE_FORBIDDEN",
        "STRATEGY_UNRESOLVED",
        "TABLE_COUNT_MISMATCH",
        "TABLE_FORBIDDEN",
        "TABLE_REQUIRED",
        "WORD_COUNT_HIGH",
        "WORD_COUNT_LOW",
    }
)


def repair_section(
    *,
    failing_section: BaseSection,
    schema: Mapping[str, Any],
    allowed_fact_ids: Collection[str],
    frozen_strategy: WritingStrategy,
    word_target: int,
    validation_errors: Sequence[ValidationIssue | str],
    model_client: object | Callable[[ComposedPrompt], object],
    unrelated_frozen_hashes: Mapping[str, str],
) -> BaseSection:
    """Replace only one failing section while guarding unrelated frozen state.

    The model-visible payload is deliberately limited to the six authorized
    repair inputs. Hashes are observed only by this local guard and are never
    included in the composed prompt.
    """

    before_hashes = _snapshot_frozen_hashes(unrelated_frozen_hashes)
    try:
        if (
            isinstance(word_target, bool)
            or not isinstance(word_target, int)
            or word_target < 0
        ):
            raise ValueError("word_target must be a non-negative integer")
        requested_codes = frozenset(
            _error_code(error) for error in validation_errors
        )
        unverifiable_codes = sorted(requested_codes - _SECTION_LOCAL_REPAIR_CODES)
        if unverifiable_codes:
            raise SectionRepairValidationError(
                "targeted section repair cannot verify report-level errors without "
                f"additional forbidden context: {unverifiable_codes}"
            )
        allowed_id_set = set(allowed_fact_ids)
        payload: dict[str, object] = {
            "failing_section": failing_section.model_dump(mode="json"),
            "schema": dict(schema),
            "allowed_fact_ids": sorted(allowed_id_set),
            "frozen_strategy": frozen_strategy.model_dump(mode="json"),
            "word_target": word_target,
            "validation_errors": [
                _serialize_error(error) for error in validation_errors
            ],
        }
        if set(payload) != _REPAIR_INPUT_KEYS:
            raise AssertionError("targeted repair payload contract changed")

        section_name = failing_section.__class__.__name__
        try:
            spec = REPAIR_PROMPT_REGISTRY[section_name]
        except KeyError as exc:
            raise TypeError(
                f"unsupported repair section type: {section_name}"
            ) from exc
        prompt = compose_prompt_spec(
            spec,
            payload,
            response_schema=schema,
            validate_variables=False,
        )
        _assert_frozen_hashes_unchanged(
            before_hashes,
            unrelated_frozen_hashes,
        )
        response = invoke_model_client(model_client, prompt)
        replacement_payload = parse_model_object(response)
        validate_schema_object_shape(replacement_payload, schema)
        replacement = failing_section.__class__.model_validate(replacement_payload)
        invalid_ids = sorted(set(replacement.used_fact_ids) - allowed_id_set)
        if invalid_ids:
            raise ValueError(
                f"repaired section introduced fact IDs outside the allowlist: {invalid_ids}"
            )
        if (
            "QUANTIFICATION_NOT_ALLOWED" in requested_codes
            and quantitative_tokens(collect_visible_text(replacement))
        ):
            raise SectionRepairValidationError(
                "repaired section still violates frozen validation: "
                "['QUANTIFICATION_NOT_ALLOWED']"
            )
        validation = validate_section(replacement, frozen_strategy, word_target)
        if not validation.is_valid:
            raise SectionRepairValidationError(
                "repaired section still violates frozen validation: "
                f"{list(validation.error_codes)}"
            )
        return replacement
    finally:
        _assert_frozen_hashes_unchanged(before_hashes, unrelated_frozen_hashes)


def _serialize_error(error: ValidationIssue | str) -> object:
    if isinstance(error, ValidationIssue):
        return error.model_dump(mode="json")
    if isinstance(error, str) and error:
        return error
    raise TypeError("validation_errors must contain ValidationIssue values or strings")


def _error_code(error: ValidationIssue | str) -> str:
    if isinstance(error, ValidationIssue):
        return error.code
    if isinstance(error, str) and error:
        return error
    raise TypeError("validation_errors must contain ValidationIssue values or strings")


def _assert_frozen_hashes_unchanged(
    before: Mapping[str, str],
    after: Mapping[str, str],
) -> None:
    after_snapshot = dict(after)
    changed = sorted(
        key
        for key in set(before) | set(after_snapshot)
        if before.get(key) != after_snapshot.get(key)
    )
    if changed:
        raise FrozenArtifactChangedError(
            f"targeted repair changed unrelated frozen hashes: {changed}"
        )


def _snapshot_frozen_hashes(hashes: Mapping[str, str]) -> dict[str, str]:
    if type(hashes) not in {dict, _MAPPING_PROXY_TYPE}:
        raise FrozenArtifactChangedError(
            "frozen-hash snapshot requires a plain dict or immutable mapping proxy"
        )
    try:
        first = dict(hashes)
        second = dict(hashes)
    except Exception as exc:
        raise FrozenArtifactChangedError(
            "frozen-hash snapshot failed during acquisition"
        ) from exc
    if first != second:
        raise FrozenArtifactChangedError(
            "frozen-hash snapshot changed during acquisition"
        )
    return first


__all__ = [
    "REPAIR_PROMPT_REGISTRY",
    "FrozenArtifactChangedError",
    "SectionRepairValidationError",
    "repair_section",
]
