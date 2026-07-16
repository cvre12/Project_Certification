import hashlib
import json
from collections.abc import Iterator, Mapping, Sequence

import pytest

from project_report.models.state import canonical_json_bytes
from project_report.paper.models import ComposedPrompt
from project_report.report.models import (
    ConclusionSection,
    TechnicalSolutionSection,
)
from project_report.report.repair import (
    REPAIR_PROMPT_REGISTRY,
    FrozenArtifactChangedError,
    SectionRepairValidationError,
    repair_section,
)
from project_report.report.validate import ValidationIssue
from project_report.writing_strategy.models import WritingStrategy


def _hash(value: object) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def _section() -> TechnicalSolutionSection:
    return TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("Updated in June 2025.",),
        modules=("Validation Layer",),
        numbered_items=(),
        table=None,
        used_fact_ids=("fact-001",),
    )


def _strategy() -> WritingStrategy:
    return WritingStrategy(
        strategy_id="technical_solution.01",
        source_node="17683823302440",
        source_index=1,
        prompt_instruction="Use a continuous technical chain.",
        table_mode="forbidden",
        table_count=0,
        numbering_mode="forbidden",
        structure_family="technical_chain",
    )


class RepairClient:
    def __init__(self, response: object, mutate=None) -> None:
        self.response = response
        self.mutate = mutate
        self.prompts: list[ComposedPrompt] = []

    def generate(self, prompt: ComposedPrompt) -> object:
        self.prompts.append(prompt)
        if self.mutate is not None:
            self.mutate()
        return self.response


def _valid_response() -> dict[str, object]:
    return {
        "section_title": "Technical Solution",
        "paragraphs": ["The validation boundary remains explicit."],
        "modules": ["Validation Layer"],
        "numbered_items": [],
        "table": None,
        "used_fact_ids": ["fact-001"],
    }


def test_repair_sends_only_authorized_section_inputs_and_returns_replacement() -> None:
    section = _section()
    strategy = _strategy()
    unrelated = ConclusionSection(
        section_title="Conclusion",
        paragraphs=("The bounded design supports reuse.",),
    )
    hashes = {
        "request": "a" * 64,
        "team": "b" * 64,
        "conclusion": _hash(unrelated),
    }
    before = dict(hashes)
    client = RepairClient(_valid_response())

    replacement = repair_section(
        failing_section=section,
        schema=TechnicalSolutionSection.model_json_schema(),
        allowed_fact_ids=("fact-001",),
        frozen_strategy=strategy,
        word_target=7,
        validation_errors=(
            ValidationIssue(
                code="DATE_FORBIDDEN",
                message="Remove the date from visible text.",
            ),
        ),
        model_client=client,
        unrelated_frozen_hashes=hashes,
    )

    assert isinstance(replacement, TechnicalSolutionSection)
    assert replacement is not section
    assert replacement.paragraphs == ("The validation boundary remains explicit.",)
    assert hashes == before
    assert _hash(unrelated) == before["conclusion"]
    payload = json.loads(client.prompts[0].user)
    assert set(payload) == {
        "failing_section",
        "schema",
        "allowed_fact_ids",
        "frozen_strategy",
        "word_target",
        "validation_errors",
    }
    assert payload["frozen_strategy"] == strategy.model_dump()
    assert client.prompts[0].response_schema == TechnicalSolutionSection.model_json_schema()


def test_repair_detects_mutation_of_unrelated_frozen_hashes() -> None:
    hashes = {"request": "a" * 64, "team": "b" * 64}
    client = RepairClient(
        _valid_response(),
        mutate=lambda: hashes.__setitem__("team", "c" * 64),
    )

    with pytest.raises(FrozenArtifactChangedError, match="team"):
        repair_section(
            failing_section=_section(),
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=7,
            validation_errors=("DATE_FORBIDDEN",),
            model_client=client,
            unrelated_frozen_hashes=hashes,
        )


def test_repair_rejects_new_fact_ids_even_if_model_returns_valid_shape() -> None:
    response = _valid_response()
    response["used_fact_ids"] = ["fact-999"]

    with pytest.raises(ValueError, match="fact-999"):
        repair_section(
            failing_section=_section(),
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=7,
            validation_errors=("FACT_ID_NOT_ALLOWED",),
            model_client=RepairClient(response),
            unrelated_frozen_hashes={"request": "a" * 64},
        )


def test_repair_does_not_rerandomize_or_replace_frozen_strategy() -> None:
    strategy = _strategy()
    before = _hash(strategy)

    repair_section(
        failing_section=_section(),
        schema=TechnicalSolutionSection.model_json_schema(),
        allowed_fact_ids=("fact-001",),
        frozen_strategy=strategy,
        word_target=7,
        validation_errors=("DATE_FORBIDDEN",),
        model_client=RepairClient(_valid_response()),
        unrelated_frozen_hashes={"strategy": before},
    )

    assert _hash(strategy) == before


def test_repair_rejects_replacement_that_still_fails_validation() -> None:
    with pytest.raises(SectionRepairValidationError, match="DATE_FORBIDDEN"):
        repair_section(
            failing_section=_section(),
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=5,
            validation_errors=("DATE_FORBIDDEN",),
            model_client=RepairClient(_section().model_dump(mode="json")),
            unrelated_frozen_hashes={"request": "a" * 64},
        )


def test_repair_date_error_rejects_unchanged_relative_timeline_language() -> None:
    section = _section().model_copy(
        update={"paragraphs": ("The next phase expands validation.",)}
    )

    with pytest.raises(SectionRepairValidationError, match="DATE_FORBIDDEN"):
        repair_section(
            failing_section=section,
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=7,
            validation_errors=("DATE_FORBIDDEN",),
            model_client=RepairClient(section.model_dump(mode="json")),
            unrelated_frozen_hashes={"request": "a" * 64},
        )


def test_repair_date_error_rejects_unchanged_temporal_bypass_language() -> None:
    section = _section().model_copy(
        update={"paragraphs": ("The review starts Monday.",)}
    )

    with pytest.raises(SectionRepairValidationError, match="DATE_FORBIDDEN"):
        repair_section(
            failing_section=section,
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=6,
            validation_errors=("DATE_FORBIDDEN",),
            model_client=RepairClient(section.model_dump(mode="json")),
            unrelated_frozen_hashes={"request": "a" * 64},
        )


def test_repair_reruns_applicable_source_attribution_checks() -> None:
    section = _section().model_copy(
        update={"paragraphs": ("This study reports bounded validation.",)}
    )

    with pytest.raises(
        SectionRepairValidationError, match="SOURCE_ATTRIBUTION_FORBIDDEN"
    ):
        repair_section(
            failing_section=section,
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=7,
            validation_errors=("SOURCE_ATTRIBUTION_FORBIDDEN",),
            model_client=RepairClient(section.model_dump(mode="json")),
            unrelated_frozen_hashes={"request": "a" * 64},
        )


def test_repair_reruns_additional_source_attribution_checks() -> None:
    section = _section().model_copy(
        update={
            "paragraphs": (
                "According to a study, validation remains bounded.",
            )
        }
    )

    with pytest.raises(
        SectionRepairValidationError, match="SOURCE_ATTRIBUTION_FORBIDDEN"
    ):
        repair_section(
            failing_section=section,
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=9,
            validation_errors=("SOURCE_ATTRIBUTION_FORBIDDEN",),
            model_client=RepairClient(section.model_dump(mode="json")),
            unrelated_frozen_hashes={"request": "a" * 64},
        )


@pytest.mark.parametrize(
    ("paragraph", "error_code"),
    (
        (
            "Le projet améliore la validation du système.",
            "NON_ENGLISH_TEXT_FORBIDDEN",
        ),
        (
            "Проект проверяет систему.",
            "NON_ENGLISH_SCRIPT_FORBIDDEN",
        ),
    ),
)
def test_repair_accepts_section_local_language_error_codes(
    paragraph: str,
    error_code: str,
) -> None:
    section = _section().model_copy(update={"paragraphs": (paragraph,)})

    replacement = repair_section(
        failing_section=section,
        schema=TechnicalSolutionSection.model_json_schema(),
        allowed_fact_ids=("fact-001",),
        frozen_strategy=_strategy(),
        word_target=7,
        validation_errors=(error_code,),
        model_client=RepairClient(_valid_response()),
        unrelated_frozen_hashes={"request": "a" * 64},
    )

    assert replacement.paragraphs == ("The validation boundary remains explicit.",)


def test_repair_accepts_the_section_local_personal_pronoun_error_code() -> None:
    section = _section().model_copy(
        update={"paragraphs": ("We validate the controller.",)}
    )

    replacement = repair_section(
        failing_section=section,
        schema=TechnicalSolutionSection.model_json_schema(),
        allowed_fact_ids=("fact-001",),
        frozen_strategy=_strategy(),
        word_target=7,
        validation_errors=("PERSONAL_PRONOUN_FORBIDDEN",),
        model_client=RepairClient(_valid_response()),
        unrelated_frozen_hashes={"request": "a" * 64},
    )

    assert replacement.paragraphs == ("The validation boundary remains explicit.",)


def test_repair_rejects_an_unchanged_personal_pronoun_violation() -> None:
    section = _section().model_copy(
        update={"paragraphs": ("We validate the controller boundary.",)}
    )

    with pytest.raises(
        SectionRepairValidationError,
        match="PERSONAL_PRONOUN_FORBIDDEN",
    ):
        repair_section(
            failing_section=section,
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=7,
            validation_errors=("PERSONAL_PRONOUN_FORBIDDEN",),
            model_client=RepairClient(section.model_dump(mode="json")),
            unrelated_frozen_hashes={"request": "a" * 64},
        )


class MutatingMapping(dict[str, object]):
    def __init__(self, payload: dict[str, object], mutate) -> None:
        super().__init__(payload)
        self._mutate = mutate

    def __iter__(self):
        self._mutate()
        return super().__iter__()


def test_frozen_hash_guard_covers_response_parsing_and_validation() -> None:
    hashes = {"request": "a" * 64, "team": "b" * 64}
    response = MutatingMapping(
        _valid_response(), lambda: hashes.__setitem__("team", "c" * 64)
    )

    with pytest.raises(FrozenArtifactChangedError, match="team"):
        repair_section(
            failing_section=_section(),
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=7,
            validation_errors=("DATE_FORBIDDEN",),
            model_client=RepairClient(response),
            unrelated_frozen_hashes=hashes,
        )


class ExplodingFactIds:
    def __init__(self, mutate) -> None:
        self._mutate = mutate

    def __iter__(self):
        self._mutate()
        raise RuntimeError("payload construction failed")

    def __len__(self) -> int:
        return 1

    def __contains__(self, value: object) -> bool:
        return False


def test_frozen_hash_guard_covers_payload_building_exception_paths() -> None:
    hashes = {"request": "a" * 64, "team": "b" * 64}

    with pytest.raises(FrozenArtifactChangedError, match="team"):
        repair_section(
            failing_section=_section(),
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=ExplodingFactIds(
                lambda: hashes.__setitem__("team", "c" * 64)
            ),
            frozen_strategy=_strategy(),
            word_target=7,
            validation_errors=("DATE_FORBIDDEN",),
            model_client=RepairClient(_valid_response()),
            unrelated_frozen_hashes=hashes,
        )


class SnapshotMutatingHashes(Mapping[str, str]):
    def __init__(self) -> None:
        self.values = {"request": "a" * 64, "team": "b" * 64}

    def __getitem__(self, key: str) -> str:
        return self.values[key]

    def __iter__(self) -> Iterator[str]:
        self.values["team"] = "c" * 64
        return iter(self.values)

    def __len__(self) -> int:
        return len(self.values)


def test_frozen_hash_guard_fails_closed_for_side_effectful_snapshot_mappings() -> None:
    hashes = SnapshotMutatingHashes()
    client = RepairClient(_valid_response())

    with pytest.raises(FrozenArtifactChangedError, match="snapshot"):
        repair_section(
            failing_section=_section(),
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=7,
            validation_errors=("DATE_FORBIDDEN",),
            model_client=client,
            unrelated_frozen_hashes=hashes,
        )

    assert client.prompts == []


class MutatingValidationErrors(Sequence[str]):
    def __init__(self, mutate) -> None:
        self._mutate = mutate
        self._mutated = False

    def __getitem__(self, index: int) -> str:
        if index != 0:
            raise IndexError(index)
        if not self._mutated:
            self._mutate()
            self._mutated = True
        return "DATE_FORBIDDEN"

    def __len__(self) -> int:
        return 1


def test_frozen_hash_snapshot_precedes_validation_error_iteration() -> None:
    hashes = {"request": "a" * 64, "team": "b" * 64}
    client = RepairClient(_valid_response())

    with pytest.raises(FrozenArtifactChangedError, match="team"):
        repair_section(
            failing_section=_section(),
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=7,
            validation_errors=MutatingValidationErrors(
                lambda: hashes.__setitem__("team", "c" * 64)
            ),
            model_client=client,
            unrelated_frozen_hashes=hashes,
        )

    assert client.prompts == []


class MutatingWordTarget(int):
    def __new__(cls, value: int, mutate):
        instance = super().__new__(cls, value)
        instance._mutate = mutate
        return instance

    def __lt__(self, other: object) -> bool:
        self._mutate()
        return super().__lt__(other)


def test_frozen_hash_snapshot_precedes_word_target_comparison() -> None:
    hashes = {"request": "a" * 64, "team": "b" * 64}
    client = RepairClient(_valid_response())

    with pytest.raises(FrozenArtifactChangedError, match="team"):
        repair_section(
            failing_section=_section(),
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=MutatingWordTarget(
                7,
                lambda: hashes.__setitem__("team", "c" * 64),
            ),
            validation_errors=("DATE_FORBIDDEN",),
            model_client=client,
            unrelated_frozen_hashes=hashes,
        )

    assert client.prompts == []


def test_repair_prompt_specs_are_versioned_in_an_immutable_registry() -> None:
    assert set(REPAIR_PROMPT_REGISTRY) == {
        "BackgroundGoalsSection",
        "ConclusionSection",
        "ExecutiveSummarySection",
        "OutcomesSection",
        "TechnicalSolutionSection",
    }
    assert all(spec.prompt_id.startswith("report.repair.") for spec in REPAIR_PROMPT_REGISTRY.values())


def test_repair_enforces_full_supplied_nested_json_schema() -> None:
    schema = TechnicalSolutionSection.model_json_schema()
    schema["properties"]["paragraphs"]["items"]["minLength"] = 80

    with pytest.raises(ValueError, match="paragraphs"):
        repair_section(
            failing_section=_section(),
            schema=schema,
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=7,
            validation_errors=("DATE_FORBIDDEN",),
            model_client=RepairClient(_valid_response()),
            unrelated_frozen_hashes={"request": "a" * 64},
        )


def test_repair_rejects_unresolved_quantification_error() -> None:
    section = _section().model_copy(
        update={
            "paragraphs": (
                "The unsupported result improves throughput by 73 percent.",
            )
        }
    )

    with pytest.raises(SectionRepairValidationError, match="QUANTIFICATION_NOT_ALLOWED"):
        repair_section(
            failing_section=section,
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=9,
            validation_errors=("QUANTIFICATION_NOT_ALLOWED",),
            model_client=RepairClient(section.model_dump(mode="json")),
            unrelated_frozen_hashes={"request": "a" * 64},
        )


def test_repair_rejects_report_level_errors_it_cannot_verify() -> None:
    client = RepairClient(_valid_response())

    with pytest.raises(SectionRepairValidationError, match="ORGANIZATION_NAME_CHANGED"):
        repair_section(
            failing_section=_section(),
            schema=TechnicalSolutionSection.model_json_schema(),
            allowed_fact_ids=("fact-001",),
            frozen_strategy=_strategy(),
            word_target=7,
            validation_errors=("ORGANIZATION_NAME_CHANGED",),
            model_client=client,
            unrelated_frozen_hashes={"request": "a" * 64},
        )

    assert client.prompts == []
