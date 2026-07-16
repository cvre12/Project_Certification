from __future__ import annotations

import json
from pathlib import Path

import pytest

from project_report.models.input import ReportRequest, WordBudget
from project_report.nlp.entities import DetectedEntity, EntityRecognizer
from project_report.paper.models import (
    ComposedPrompt,
    ProhibitedPaperMetadata,
    TechnicalFact,
    TechnicalFacts,
)
from project_report.report.humanize import SectionHumanizationError, humanize_section
from project_report.report.models import (
    BackgroundGoalsSection,
    ConclusionSection,
    StructuredTable,
)
from project_report.report.validate import (
    ReportValidationContext,
    validation_context_from_frozen_inputs,
)
from project_report.writing_strategy.models import (
    WritingStrategy,
    WritingStrategySelection,
)


class RecordingModelClient:
    def __init__(self, response: object) -> None:
        self.response = response
        self.prompts: list[ComposedPrompt] = []

    def generate(self, prompt: ComposedPrompt) -> object:
        self.prompts.append(prompt)
        return self.response


class RaisingModelClient:
    def generate(self, prompt: ComposedPrompt) -> object:
        raise RuntimeError("model unavailable")


class FakeEntityRecognizer:
    def __init__(
        self,
        orgs: tuple[str, ...] = (),
        persons: tuple[str, ...] = (),
    ) -> None:
        self._orgs = orgs
        self._persons = persons

    def recognize(self, text: str) -> tuple[DetectedEntity, ...]:
        organizations = tuple(
            DetectedEntity(
                text=organization,
                label="ORG",
                start=text.index(organization),
                end=text.index(organization) + len(organization),
            )
            for organization in self._orgs
            if organization in text
        )
        persons = tuple(
            DetectedEntity(
                text=person,
                label="PERSON",
                start=text.index(person),
                end=text.index(person) + len(person),
            )
            for person in self._persons
            if person in text
        )
        return organizations + persons


class RaisingEntityRecognizer:
    def recognize(self, text: str) -> tuple[DetectedEntity, ...]:
        raise RuntimeError("recognizer unavailable")


@pytest.fixture
def conclusion_section() -> ConclusionSection:
    return ConclusionSection(
        section_title="Conclusion",
        paragraphs=("The controller validates the system.",),
        numbered_items=(),
        used_fact_ids=(),
    )


@pytest.fixture
def conclusion_schema() -> dict[str, object]:
    repo_root = Path(__file__).parents[2]
    return json.loads(
        (repo_root / "assets/prompts/schemas/conclusion.schema.json").read_text(
            encoding="utf-8"
        )
    )


@pytest.fixture
def entity_recognizer() -> EntityRecognizer:
    return FakeEntityRecognizer(orgs=())


def _technical_facts(
    *,
    facts: tuple[TechnicalFact, ...] = (),
    prohibited: ProhibitedPaperMetadata | None = None,
) -> TechnicalFacts:
    return TechnicalFacts(
        facts=facts,
        technical_terms=(),
        prohibited=prohibited
        or ProhibitedPaperMetadata(
            paper_title=None,
            authors=(),
            affiliations=(),
            organizations=(),
            doi=None,
            publication_details=(),
            dates=(),
            references_citations=(),
            patents_ip_identifiers=(),
            formulas_equations=(),
            figure_table_content_captions=(),
        ),
    )


def _validation_context(
    technical_facts: TechnicalFacts | None = None,
) -> ReportValidationContext:
    request = ReportRequest(
        name="Iris Vale",
        organization="Northbridge Systems",
        position="Research Lead",
        work_content="Applied research and system validation.",
        team_position=1,
        total_words=120,
        pdf_path=Path("paper.pdf"),
        output_language="English",
    )
    budget = WordBudget(
        total=120,
        executive_summary=20,
        background_goals=30,
        team=10,
        technical_solution=30,
        outcomes=20,
        conclusion=10,
    )
    strategy = WritingStrategy(
        strategy_id="technical_solution_001",
        source_node="17683823302440",
        source_index=1,
        prompt_instruction="Use a continuous technical flow.",
        table_mode="forbidden",
        table_count=0,
        numbering_mode="forbidden",
        structure_family="continuous_flow",
    )
    strategies = WritingStrategySelection(
        background_goal=strategy,
        goal_presentation=strategy,
        technical_solution=strategy,
        outcomes=strategy,
    )
    return validation_context_from_frozen_inputs(
        request=request,
        budget=budget,
        strategies=strategies,
        technical_facts=technical_facts or _technical_facts(),
    )


@pytest.fixture
def report_validation_context() -> ReportValidationContext:
    return _validation_context()


def _response(
    paragraph: str = "The controller validates the system.",
    *,
    used_fact_ids: list[str] | None = None,
    numbered_items: list[str] | None = None,
) -> dict[str, object]:
    return {
        "section_title": "Conclusion",
        "paragraphs": [paragraph],
        "numbered_items": numbered_items or [],
        "used_fact_ids": used_fact_ids or [],
    }


def _humanize(
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
    client: RecordingModelClient,
    *,
    allowed_fact_ids: tuple[str, ...] = (),
    allowed_quantitative_claims: tuple[str, ...] = (),
    word_target: int = 5,
) -> ConclusionSection:
    result = humanize_section(
        "conclusion",
        conclusion_section,
        schema=conclusion_schema,
        selected_language="English",
        primary_organization="Northbridge Systems",
        allowed_fact_ids=allowed_fact_ids,
        allowed_quantitative_claims=allowed_quantitative_claims,
        word_target=word_target,
        model_client=client,
        validation_context=report_validation_context,
        entity_recognizer=entity_recognizer,
    )
    assert isinstance(result, ConclusionSection)
    return result


def test_humanizer_exposes_exact_payload_keys_and_project_override(
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    client = RecordingModelClient(response=_response())

    result = _humanize(
        conclusion_section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        client,
    )

    assert result == conclusion_section
    assert set(json.loads(client.prompts[0].user)) == {
        "section",
        "schema",
        "selected_language",
        "primary_organization",
        "allowed_fact_ids",
        "allowed_quantitative_claims",
        "word_target",
        "pronoun_policy",
    }
    system = client.prompts[0].system
    assert "project-override" in system
    assert "one JSON object" in system
    assert "draft/audit/final" in system
    assert "Do not add a personality" in system
    assert "Do not introduce dates" in system


@pytest.mark.parametrize(
    ("response", "expected_code"),
    (
        ({**_response(), "commentary": "Looks natural."}, "JSON_SCHEMA_INVALID"),
        (
            {
                "section_title": "Conclusion",
                "paragraphs": ["The controller validates the system."],
                "used_fact_ids": [],
            },
            "JSON_SCHEMA_INVALID",
        ),
    ),
)
def test_humanizer_requires_one_complete_exact_schema_object(
    response: dict[str, object],
    expected_code: str,
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    with pytest.raises(SectionHumanizationError, match=expected_code):
        _humanize(
            conclusion_section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=response),
        )


@pytest.mark.parametrize(
    "response",
    (
        {**_response(), "section_title": "Closing Notes"},
        {
            **_response(),
            "paragraphs": [
                "The controller validates the system.",
                "Validation remains bounded.",
            ],
        },
    ),
)
def test_humanizer_preserves_headings_and_content_structure(
    response: dict[str, object],
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    with pytest.raises(SectionHumanizationError, match="SECTION_STRUCTURE_CHANGED"):
        _humanize(
            conclusion_section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=response),
            word_target=5 if response["section_title"] != "Conclusion" else 8,
        )


def test_humanizer_rejects_rewrite_that_adds_personal_pronoun(
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    with pytest.raises(
        SectionHumanizationError, match="PERSONAL_PRONOUN_FORBIDDEN"
    ):
        _humanize(
            conclusion_section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response("We validate the system.")),
            word_target=4,
        )


@pytest.mark.parametrize(
    ("paragraph", "expected_code"),
    (
        ("Le contrôleur valide le système.", "NON_ENGLISH_TEXT_FORBIDDEN"),
        ("The controller validated the system in 2025.", "DATE_FORBIDDEN"),
        ("The controller follows DOI 10.1000/xyz123.", "PUBLICATION_METADATA_FORBIDDEN"),
    ),
)
def test_humanizer_rejects_language_time_and_source_metadata_violations(
    paragraph: str,
    expected_code: str,
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    with pytest.raises(SectionHumanizationError, match=expected_code):
        _humanize(
            conclusion_section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(paragraph)),
            word_target=5 if expected_code != "DATE_FORBIDDEN" else 7,
        )


def test_humanizer_rejects_source_metadata_even_when_the_rewrite_retains_it(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    paragraph = "The controller follows DOI 10.1000/xyz123."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(
        SectionHumanizationError, match="PUBLICATION_METADATA_FORBIDDEN"
    ):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(paragraph)),
            word_target=4,
        )


def test_humanizer_preserves_fact_ids_exactly(
    conclusion_schema: dict[str, object],
    entity_recognizer: EntityRecognizer,
) -> None:
    fact = TechnicalFact(
        fact_id="fact-1",
        category="validation_methods",
        statement="The controller validates the system.",
        source_pages=(1,),
        confidence=0.9,
        allowed_for_report=True,
    )
    context = _validation_context(_technical_facts(facts=(fact,)))
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=("The controller validates the system.",),
        numbered_items=(),
        used_fact_ids=("fact-1",),
    )

    with pytest.raises(SectionHumanizationError, match="FACT_IDS_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            context,
            entity_recognizer,
            RecordingModelClient(response=_response()),
            allowed_fact_ids=("fact-1",),
        )


def test_humanizer_fails_closed_when_fact_authorities_disagree(
    conclusion_schema: dict[str, object],
    entity_recognizer: EntityRecognizer,
) -> None:
    fact = TechnicalFact(
        fact_id="fact-1",
        category="validation_methods",
        statement="The controller validates the system.",
        source_pages=(1,),
        confidence=0.9,
        allowed_for_report=True,
    )
    inconsistent_context = _validation_context(
        _technical_facts(facts=(fact,))
    ).model_copy(update={"allowed_fact_ids": frozenset()})
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=("The controller validates the system.",),
        numbered_items=(),
        used_fact_ids=("fact-1",),
    )
    client = RecordingModelClient(
        response=_response(used_fact_ids=["fact-1"])
    )

    with pytest.raises(SectionHumanizationError, match="FACT_AUTHORITY_MISMATCH"):
        _humanize(
            section,
            conclusion_schema,
            inconsistent_context,
            entity_recognizer,
            client,
            allowed_fact_ids=("fact-1",),
        )
    assert client.prompts == []


def test_humanizer_rejects_original_fact_ids_outside_the_caller_subset_before_model(
    conclusion_schema: dict[str, object],
    entity_recognizer: EntityRecognizer,
) -> None:
    facts = tuple(
        TechnicalFact(
            fact_id=f"fact-{index}",
            category="validation_methods",
            statement=f"Controller channel {index} remains bounded.",
            source_pages=(index,),
            confidence=0.9,
            allowed_for_report=True,
        )
        for index in (1, 2)
    )
    context = _validation_context(_technical_facts(facts=facts))
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=("The controller validates the system.",),
        numbered_items=(),
        used_fact_ids=("fact-2",),
    )
    client = RecordingModelClient(
        response=_response(used_fact_ids=["fact-2"])
    )

    with pytest.raises(SectionHumanizationError, match="FACT_ID_NOT_ALLOWED"):
        _humanize(
            section,
            conclusion_schema,
            context,
            entity_recognizer,
            client,
            allowed_fact_ids=("fact-1",),
        )
    assert client.prompts == []


def test_humanizer_preserves_quantities_instead_of_only_using_an_allowlist(
    conclusion_schema: dict[str, object],
    entity_recognizer: EntityRecognizer,
) -> None:
    fact = TechnicalFact(
        fact_id="fact-1",
        category="measurable_findings",
        statement="The controller validates 12 channels and 13 channels.",
        source_pages=(1,),
        confidence=0.9,
        allowed_for_report=True,
    )
    context = _validation_context(_technical_facts(facts=(fact,)))
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=("The controller validates 12 channels.",),
        numbered_items=(),
        used_fact_ids=("fact-1",),
    )

    with pytest.raises(SectionHumanizationError, match="QUANTITIES_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            context,
            entity_recognizer,
            RecordingModelClient(
                response=_response(
                    "The controller validates 13 channels.",
                    used_fact_ids=["fact-1"],
                )
            ),
            allowed_fact_ids=("fact-1",),
            allowed_quantitative_claims=("12 channels", "13 channels"),
        )


def test_humanizer_fails_closed_when_quantity_authorities_disagree(
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    entity_recognizer: EntityRecognizer,
) -> None:
    fact = TechnicalFact(
        fact_id="fact-1",
        category="measurable_findings",
        statement="The controller validates 12 channels.",
        source_pages=(1,),
        confidence=0.9,
        allowed_for_report=True,
    )
    inconsistent_context = _validation_context(
        _technical_facts(facts=(fact,))
    ).model_copy(update={"allowed_quantitative_claims": ("13 channels",)})
    client = RecordingModelClient(response=_response())

    with pytest.raises(
        SectionHumanizationError, match="QUANTITY_AUTHORITY_MISMATCH"
    ):
        _humanize(
            conclusion_section,
            conclusion_schema,
            inconsistent_context,
            entity_recognizer,
            client,
        )
    assert client.prompts == []


def test_humanizer_rejects_quantity_token_wrapped_in_unapproved_claim(
    conclusion_schema: dict[str, object],
    entity_recognizer: EntityRecognizer,
) -> None:
    fact = TechnicalFact(
        fact_id="fact-1",
        category="measurable_findings",
        statement="The controller validates 12 channels.",
        source_pages=(1,),
        confidence=0.9,
        allowed_for_report=True,
    )
    context = _validation_context(_technical_facts(facts=(fact,)))
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=("The controller validates 12 channels.",),
        numbered_items=(),
        used_fact_ids=("fact-1",),
    )
    client = RecordingModelClient(
        response=_response(
            "The controller validates 12 channels.",
            used_fact_ids=["fact-1"],
        )
    )

    with pytest.raises(
        SectionHumanizationError, match="QUANTITY_AUTHORITY_INVALID"
    ):
        _humanize(
            section,
            conclusion_schema,
            context,
            entity_recognizer,
            client,
            allowed_fact_ids=("fact-1",),
            allowed_quantitative_claims=(
                "An unapproved sentence happens to contain 12 channels.",
            ),
        )
    assert client.prompts == []


def test_humanizer_rejects_original_quantities_outside_caller_subset_before_model(
    conclusion_schema: dict[str, object],
    entity_recognizer: EntityRecognizer,
) -> None:
    fact = TechnicalFact(
        fact_id="fact-1",
        category="measurable_findings",
        statement="The controller validates 12 channels and 13 channels.",
        source_pages=(1,),
        confidence=0.9,
        allowed_for_report=True,
    )
    context = _validation_context(_technical_facts(facts=(fact,)))
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=("The controller validates 13 channels.",),
        numbered_items=(),
        used_fact_ids=("fact-1",),
    )
    client = RecordingModelClient(
        response=_response(
            "The controller validates 13 channels.",
            used_fact_ids=["fact-1"],
        )
    )

    with pytest.raises(SectionHumanizationError, match="QUANTIFICATION_NOT_ALLOWED"):
        _humanize(
            section,
            conclusion_schema,
            context,
            entity_recognizer,
            client,
            allowed_fact_ids=("fact-1",),
            allowed_quantitative_claims=("12 channels",),
        )
    assert client.prompts == []


@pytest.mark.parametrize(
    "rewritten",
    (
        "The controller destroys the system.",
        "The archive stores unrelated records.",
        "The controller validates the system and destroys records.",
    ),
)
def test_humanizer_rejects_changed_or_added_factual_lexical_anchors(
    rewritten: str,
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    client = RecordingModelClient(response=_response(rewritten))

    with pytest.raises(SectionHumanizationError, match="FACT_CONTENT_CHANGED"):
        _humanize(
            conclusion_section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=8 if "and" in rewritten else 5,
        )


def test_humanizer_allows_only_explicit_style_filler_removal(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=("Additionally, the controller validates the system.",),
        numbered_items=(),
        used_fact_ids=(),
    )

    result = _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response()),
        word_target=5,
    )

    assert result.paragraphs == ("The controller validates the system.",)


@pytest.mark.parametrize(
    ("original", "rewritten"),
    (
        (
            "The signal moves to the controller.",
            "The signal moves from the controller.",
        ),
        (
            "The controller validates input and output.",
            "The controller validates input or output.",
        ),
        (
            "The controller is validated by the module.",
            "The controller is validated for the module.",
        ),
        (
            "The controller operates in the module.",
            "The controller operates on the module.",
        ),
        (
            "Validation flows from input to output.",
            "Validation flows to input from output.",
        ),
    ),
)
def test_humanizer_preserves_ordered_factual_relation_words(
    original: str,
    rewritten: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(original,),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(SectionHumanizationError, match="FACT_CONTENT_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=len(rewritten.removesuffix(".").split()),
        )


@pytest.mark.parametrize(
    ("original", "rewritten"),
    (
        (
            "The controller validates the system.",
            "The controller validates the system?",
        ),
        (
            "The controller validates the system.",
            "The controller validates the system!",
        ),
        (
            "The controller validates the system",
            "The controller validates the system?",
        ),
        (
            "The controller validates input, and the module validates output.",
            "The controller validates input; and the module validates output.",
        ),
        (
            "The controller validates input: the module rejects output.",
            "The controller validates input, the module rejects output.",
        ),
    ),
)
def test_humanizer_preserves_sentence_mode_and_punctuation_attachment(
    original: str,
    rewritten: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(original,),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=len(rewritten.rstrip(".?!").replace(",", "").replace(";", "").replace(":", "").split()),
        )


@pytest.mark.parametrize(
    ("original", "rewritten"),
    (
        (
            '"The controller validates the system."',
            "The controller validates the system.",
        ),
        (
            "The controller validates the system.",
            '"The controller validates the system."',
        ),
        (
            '"The controller validates the system."',
            "“The controller validates the system.”",
        ),
        (
            "The 'controller' validates the system.",
            "The ‘controller’ validates the system.",
        ),
        (
            "The controller validates the system.",
            "The 'controller' validates the system.",
        ),
    ),
)
def test_humanizer_freezes_quote_surface_pairing_and_nesting(
    original: str,
    rewritten: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(original,),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=5,
        )


@pytest.mark.parametrize(
    "quoted",
    (
        "＂The controller validates the system.＂",
        "«The controller validates the system.»",
        "‹The controller validates the system.›",
        "„The controller validates the system.‟",
        "‚The controller validates the system.‛",
        "`The controller validates the system.`",
    ),
)
def test_humanizer_freezes_generalized_quote_like_surfaces(
    quoted: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    original = '"The controller validates the system."'
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(original,),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(quoted)),
            word_target=5,
        )


@pytest.mark.parametrize(
    "quoted",
    (
        "＂The controller validates the system.＂",
        "«The controller validates the system.»",
        "‹The controller validates the system.›",
        "„The controller validates the system.‟",
        "‚The controller validates the system.‛",
        "`The controller validates the system.`",
    ),
)
def test_humanizer_accepts_unchanged_supported_quote_pairs(
    quoted: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(quoted,),
        numbered_items=(),
        used_fact_ids=(),
    )

    result = _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(quoted)),
        word_target=5,
    )

    assert result == section


@pytest.mark.parametrize(
    "as_original",
    (True, False),
)
def test_humanizer_fails_closed_on_unknown_quote_like_surface_before_or_after_model(
    as_original: bool,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    unsupported = "❝The controller validates the system.❞"
    plain = "The controller validates the system."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=((unsupported if as_original else plain),),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(
        response=_response(plain if as_original else unsupported)
    )

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=5,
        )
    if as_original:
        assert client.prompts == []


@pytest.mark.parametrize(
    ("opening", "closing"),
    (
        ("「", "」"),
        ("『", "』"),
        ("〈", "〉"),
        ("《", "》"),
    ),
)
def test_humanizer_freezes_cjk_quote_pairs_as_raw_structural_events(
    opening: str,
    closing: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    plain = "The controller validates the system."
    quoted = f"{opening}{plain}{closing}"
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(plain,),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(quoted)),
            word_target=5,
        )


@pytest.mark.parametrize(
    "quoted",
    (
        "「The controller validates the system.」",
        "『The controller validates the system.』",
        "〈The controller validates the system.〉",
        "《The controller validates the system.》",
    ),
)
def test_humanizer_accepts_unchanged_balanced_cjk_quote_pairs(
    quoted: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(quoted,),
        numbered_items=(),
        used_fact_ids=(),
    )

    assert _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(quoted)),
        word_target=5,
    ) == section


def test_humanizer_rejects_deleting_cjk_scare_quotes(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    plain = "The controller validates the system."
    quoted = f"「{plain}」"
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(quoted,),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(plain)),
            word_target=5,
        )


def test_humanizer_accepts_nested_balanced_cjk_quote_pairs(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    paragraph = "「The 『controller』 validates the system.」"
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    assert _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(paragraph)),
        word_target=5,
    ) == section


def test_humanizer_rejects_unbalanced_cjk_quote_before_model(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    paragraph = "「The controller validates the system."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(paragraph))

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=5,
        )
    assert client.prompts == []


def test_humanizer_rejects_mismatched_nested_cjk_quote_before_model(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    paragraph = "「The controller validates the system.』"
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(paragraph))

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=5,
        )
    assert client.prompts == []


@pytest.mark.parametrize(
    ("original_surface", "replacement_surface"),
    (
        ("§", "※"),
        ("∑", "√"),
        ("⟦", "⟨"),
    ),
)
def test_humanizer_freezes_every_unknown_punctuation_or_symbol_surface(
    original_surface: str,
    replacement_surface: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    original = f"The controller {original_surface} validates the system."
    rewritten = f"The controller {replacement_surface} validates the system."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(original,),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=5,
        )


@pytest.mark.parametrize("unknown_surface", ("※", "∑", "⟦"))
@pytest.mark.parametrize("as_original", (True, False))
def test_humanizer_rejects_unknown_structural_surface_addition_or_deletion(
    unknown_surface: str,
    as_original: bool,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    plain = "The controller validates the system."
    marked = f"The controller {unknown_surface} validates the system."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=((marked if as_original else plain),),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(
                response=_response(plain if as_original else marked)
            ),
            word_target=5,
        )


def test_humanizer_allows_exact_unchanged_technical_symbol_surface(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    paragraph = "The controller ∑ validates the system."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    assert _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(paragraph)),
        word_target=5,
    ) == section


@pytest.mark.parametrize(
    ("original", "rewritten"),
    (
        (
            "The controller, bounded, validates the system.",
            "The controller — bounded — validates the system.",
        ),
        (
            "The controller (bounded) validates the system.",
            "The controller – bounded – validates the system.",
        ),
        (
            "The controller, bounded, validates the system.",
            "The controller -- bounded -- validates the system.",
        ),
    ),
)
def test_humanizer_rejects_dash_replacement_for_clause_punctuation(
    original: str,
    rewritten: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(original,),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(SectionHumanizationError, match="DASH_FORBIDDEN"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=6,
        )


def test_humanizer_fails_closed_before_model_when_original_contains_dash(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    paragraph = "The controller — bounded — validates the system."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(paragraph))

    with pytest.raises(SectionHumanizationError, match="DASH_FORBIDDEN"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=6,
        )
    assert client.prompts == []


@pytest.mark.parametrize(
    "rewritten",
    (
        "The controller ― bounded ― validates the system.",
        "The controller--bounded validates the system.",
        "The controller---bounded validates the system.",
        "The controller--+bounded validates the system.",
    ),
)
def test_humanizer_rejects_generalized_dash_surfaces(
    rewritten: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    original = "The controller, bounded, validates the system."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(original,),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(SectionHumanizationError, match="DASH_FORBIDDEN"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=6,
        )


def test_humanizer_rejects_noncompound_single_ascii_hyphen_before_model(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    paragraph = "The controller - bounded - validates the system."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(paragraph))

    with pytest.raises(SectionHumanizationError, match="DASH_FORBIDDEN"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=6,
        )
    assert client.prompts == []


def test_humanizer_allows_word_internal_single_hyphen_compound(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    paragraph = "The real-time controller validates the system."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    result = _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(paragraph)),
        word_target=6,
    )

    assert result == section


def test_humanizer_allows_numeric_single_hyphen_sign_context(
    conclusion_schema: dict[str, object],
    entity_recognizer: EntityRecognizer,
) -> None:
    fact = TechnicalFact(
        fact_id="fact-1",
        category="measurable_findings",
        statement="The controller accepts -12 units.",
        source_pages=(1,),
        confidence=0.9,
        allowed_for_report=True,
    )
    context = _validation_context(_technical_facts(facts=(fact,)))
    paragraph = "The controller accepts -12 units."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=("fact-1",),
    )

    result = _humanize(
        section,
        conclusion_schema,
        context,
        entity_recognizer,
        RecordingModelClient(
            response=_response(paragraph, used_fact_ids=["fact-1"])
        ),
        allowed_fact_ids=("fact-1",),
        allowed_quantitative_claims=("-12 units",),
        word_target=4,
    )

    assert result == section


@pytest.mark.parametrize(
    ("quantity_surface", "canonical_quantity"),
    (
        ("-.5 V", "-0.5 v"),
        ("-½ V", "-1/2 v"),
    ),
)
def test_humanizer_allows_authorized_signed_fraction_quantity_grammar(
    quantity_surface: str,
    canonical_quantity: str,
    conclusion_schema: dict[str, object],
    entity_recognizer: EntityRecognizer,
) -> None:
    paragraph = f"The controller accepts {quantity_surface}."
    fact = TechnicalFact(
        fact_id="fact-1",
        category="measurable_findings",
        statement=paragraph,
        source_pages=(1,),
        confidence=0.9,
        allowed_for_report=True,
    )
    context = _validation_context(_technical_facts(facts=(fact,)))
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=("fact-1",),
    )

    result = _humanize(
        section,
        conclusion_schema,
        context,
        entity_recognizer,
        RecordingModelClient(
            response=_response(paragraph, used_fact_ids=["fact-1"])
        ),
        allowed_fact_ids=("fact-1",),
        allowed_quantitative_claims=(canonical_quantity,),
        word_target=4,
    )

    assert result == section


@pytest.mark.parametrize(
    "paragraph",
    (
        "The controller's checksum doesn't change.",
        "The controller’s checksum doesn’t change.",
    ),
)
def test_humanizer_does_not_treat_contractions_or_possessives_as_quotes(
    paragraph: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    result = _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(paragraph)),
        word_target=5,
    )

    assert result == section


@pytest.mark.parametrize(
    "paragraph",
    (
        "The controllers' checksum remains bounded.",
        "The controllers’ checksum remains bounded.",
        "James' controller remains bounded.",
    ),
)
def test_humanizer_treats_plural_possessive_apostrophe_as_structural_marker(
    paragraph: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    result = _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(paragraph)),
        word_target=5 if paragraph.startswith("The") else 4,
    )

    assert result == section


@pytest.mark.parametrize(
    "rewritten",
    (
        "The controllers checksum remains bounded.",
        "The controllers’ checksum remains bounded.",
    ),
)
def test_humanizer_freezes_plural_possessive_apostrophe_surface(
    rewritten: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    original = "The controllers' checksum remains bounded."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(original,),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=5,
        )


def test_humanizer_balances_quotes_around_plural_word_instead_of_treating_possessive(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    paragraph = "The 'controllers' validate the system."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    result = _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(paragraph)),
        word_target=5,
    )

    assert result == section


@pytest.mark.parametrize(
    "paragraph",
    (
        "The 'validated controllers' remain bounded.",
        "The ‘validated controllers’ remain bounded.",
        "The controllers' outputs remain bounded.",
        "The controllers’ outputs remain bounded.",
        'The "controllers\' outputs" remain bounded.',
        'The "\'validated controllers\' outputs" remain bounded.',
        'The "‘validated controllers’ outputs" remain bounded.',
    ),
)
def test_humanizer_uses_quote_stack_before_plural_possessive_disambiguation(
    paragraph: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    assert _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(paragraph)),
        word_target=len(paragraph.replace('"', "").replace("'", "").split()),
    ) == section


@pytest.mark.parametrize(
    "paragraph",
    (
        "The outputs are controllers'",
        "The outputs are controllers’",
        "The outputs are controllers'.",
        "The outputs are controllers’.",
        "The outputs are controllers'?",
        "The outputs are controllers’?",
        "The outputs are controllers'!",
        "The outputs are controllers’!",
        "The outputs are controllers', while inputs remain bounded.",
        "The outputs are controllers’, while inputs remain bounded.",
        "The outputs are controllers'; inputs remain bounded.",
        "The outputs are controllers’; inputs remain bounded.",
    ),
)
def test_humanizer_treats_absolute_plural_possessives_as_structural_markers(
    paragraph: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    assert _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(paragraph)),
        word_target=len(paragraph.replace(",", "").replace(";", "").split()),
    ) == section


@pytest.mark.parametrize(
    "paragraph",
    (
        "The 'controllers' remain bounded.",
        "The ‘controllers’ remain bounded.",
        'The outputs are "controllers\'."',
        'The outputs are "controllers’."',
    ),
)
def test_humanizer_prioritizes_quoted_plural_closing_and_outer_quote_possessive(
    paragraph: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    assert _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(paragraph)),
        word_target=len(paragraph.replace('"', "").replace("'", "").split()),
    ) == section


@pytest.mark.parametrize(
    "paragraph",
    (
        "The output is controller'.",
        "The output is controller’.",
    ),
)
def test_humanizer_fails_closed_on_non_plural_stray_apostrophe_before_model(
    paragraph: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(paragraph))

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=4,
        )
    assert client.prompts == []


@pytest.mark.parametrize(
    "paragraph",
    (
        'The outputs are "controllers\'"',
        'The outputs are "controllers’"',
        "The outputs are “controllers'”",
        "The outputs are “controllers’”",
        "The outputs are (controllers').",
        "The outputs are (controllers’).",
        "The outputs are [controllers'].",
        "The outputs are [controllers’].",
        "The outputs are {controllers'}.",
        "The outputs are {controllers’}.",
    ),
)
def test_humanizer_allows_plural_possessive_before_bounded_outer_closers(
    paragraph: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(paragraph))

    assert _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        client,
        word_target=len(paragraph.replace('"', "").replace("'", "").split()),
    ) == section
    assert len(client.prompts) == 1


@pytest.mark.parametrize(
    "paragraph",
    (
        'The outputs are "\'validated controllers\'"',
        "The outputs are “‘validated controllers’”",
    ),
)
def test_humanizer_keeps_compatible_quoted_plural_closing_ahead_of_outer_closer(
    paragraph: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    assert _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(paragraph)),
        word_target=5,
    ) == section


@pytest.mark.parametrize(
    "paragraph",
    (
        'The output is "controller\'"',
        'The output is "controller’"',
        "The output is (controller').",
        "The output is (controller’).",
    ),
)
def test_humanizer_fails_closed_on_non_plural_apostrophe_before_outer_closer(
    paragraph: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(paragraph))

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=4,
        )
    assert client.prompts == []


def test_humanizer_rejects_unbalanced_original_quote_before_model(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    paragraph = "The 'controller validates the system."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(paragraph))

    with pytest.raises(SectionHumanizationError, match="PUNCTUATION_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=5,
        )
    assert client.prompts == []


@pytest.mark.parametrize(
    "filler",
    ("Actually", "Additionally", "Clearly", "Notably"),
)
def test_humanizer_rejects_style_filler_insertion(
    filler: str,
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    rewritten = f"{filler}, the controller validates the system."

    with pytest.raises(SectionHumanizationError, match="STYLE_FILLER_ADDED"):
        _humanize(
            conclusion_section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=6,
        )


@pytest.mark.parametrize(
    ("original", "rewritten"),
    (
        (
            "Clearly, the controller validates the system.",
            "The clearly controller validates the system.",
        ),
        (
            "The controller clearly validates the system.",
            "The clearly controller validates the system.",
        ),
        (
            "The controller, clearly, validates the system.",
            "The controller clearly, validates the system.",
        ),
    ),
)
def test_humanizer_rejects_style_filler_surface_movement(
    original: str,
    rewritten: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(original,),
        numbered_items=(),
        used_fact_ids=(),
    )

    with pytest.raises(SectionHumanizationError, match="STYLE_FILLER_ADDED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=6,
        )


def test_humanizer_allows_strict_validation_nominalization(
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    result = _humanize(
        conclusion_section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(
            response=_response(
                "The controller performs validation of the system."
            )
        ),
        word_target=7,
    )

    assert result.paragraphs == (
        "The controller performs validation of the system.",
    )


@pytest.mark.parametrize(
    "rewritten",
    (
        "The system performs validation of the controller.",
        "The controller performs destruction of the system.",
        "The controller performs validation for the system.",
    ),
)
def test_humanizer_rejects_dangerous_nominalization_neighbors(
    rewritten: str,
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    with pytest.raises(SectionHumanizationError, match="FACT_CONTENT_CHANGED"):
        _humanize(
            conclusion_section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=7,
        )


@pytest.mark.parametrize(
    "rewritten",
    (
        "Controller the performs validation of system the.",
        "The the controller performs validation of the system.",
        "The controller performs the validation of the system.",
        "Controller performs validation of the system the.",
    ),
)
def test_humanizer_rejects_invalid_nominalization_article_grammar(
    rewritten: str,
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    with pytest.raises(SectionHumanizationError, match="FACT_CONTENT_CHANGED"):
        _humanize(
            conclusion_section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=len(rewritten.removesuffix(".").split()),
        )


def test_humanizer_rejects_person_outside_frozen_name_authority(
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
) -> None:
    with pytest.raises(SectionHumanizationError, match="PERSON_NAME_CHANGED"):
        _humanize(
            conclusion_section,
            conclusion_schema,
            report_validation_context,
            FakeEntityRecognizer(persons=("Ada Lovelace",)),
            RecordingModelClient(
                response=_response("Ada Lovelace validates the controller.")
            ),
            word_target=5,
        )


@pytest.mark.parametrize(
    "rewritten",
    (
        "According to approved evidence, the controller validates the system.",
        "The study reports that the controller validates the system.",
        "Research by Ada Lovelace validates the controller.",
    ),
)
def test_humanizer_rejects_deterministic_source_attribution_forms(
    rewritten: str,
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    with pytest.raises(
        SectionHumanizationError, match="SOURCE_ATTRIBUTION_FORBIDDEN"
    ):
        _humanize(
            conclusion_section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=len(rewritten.replace(",", "").replace(".", "").split()),
        )


@pytest.mark.parametrize(
    "attribution",
    (
        "The study presents the method.",
        "The study proposed the method.",
        "The study demonstrates the method.",
        "The study examined the method.",
        "The study introduces the method.",
        "The study explained the method.",
        "The study defines the method.",
        "The study documented the method.",
        "The study observes the method.",
        "The study identified the method.",
        "The study analyzes the method.",
        "The study evaluated the method.",
    ),
)
def test_humanizer_preflight_rejects_extended_source_reporting_verbs(
    attribution: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(attribution,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(attribution))

    with pytest.raises(
        SectionHumanizationError, match="SOURCE_ATTRIBUTION_FORBIDDEN"
    ):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=len(attribution.removesuffix(".").split()),
        )
    assert client.prompts == []


@pytest.mark.parametrize(
    "attribution",
    (
        "The study has demonstrated the method.",
        "The paper is presenting the method.",
        "The article was examined by researchers.",
        "The findings have shown the method.",
        "The study has been evaluated.",
        "The paper was introduced.",
        "The research may indicate the method.",
    ),
)
def test_humanizer_preflight_rejects_auxiliary_source_attribution(
    attribution: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(attribution,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(attribution))

    with pytest.raises(
        SectionHumanizationError, match="SOURCE_ATTRIBUTION_FORBIDDEN"
    ):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=len(attribution.removesuffix(".").split()),
        )
    assert client.prompts == []


@pytest.mark.parametrize(
    "attribution",
    (
        "The studies have demonstrated the method.",
        "The papers have shown the method.",
        "The study may have been being evaluated.",
        "The study has clearly demonstrated the method.",
        "The research does indicate the method.",
        "The paper did not demonstrate the method.",
    ),
)
def test_humanizer_preflight_rejects_token_walked_source_attribution(
    attribution: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(attribution,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(attribution))

    with pytest.raises(
        SectionHumanizationError, match="SOURCE_ATTRIBUTION_FORBIDDEN"
    ):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=len(attribution.removesuffix(".").split()),
        )
    assert client.prompts == []


@pytest.mark.parametrize(
    "attribution",
    (
        "The studies don't clearly demonstrate the method.",
        "The studies don’t clearly demonstrate the method.",
        "The study hasn't demonstrated the method.",
        "The study hasn’t demonstrated the method.",
        "The research cannot demonstrate the method.",
        "The paper won't indicate the method.",
        "The paper won’t indicate the method.",
    ),
)
def test_humanizer_preflight_expands_audited_source_bridge_contractions(
    attribution: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(attribution,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(attribution))

    with pytest.raises(
        SectionHumanizationError, match="SOURCE_ATTRIBUTION_FORBIDDEN"
    ):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=len(attribution.removesuffix(".").split()),
        )
    assert client.prompts == []


@pytest.mark.parametrize(
    "attribution",
    (
        "The study shan't demonstrate the method.",
        "The study shan’t demonstrate the method.",
        "The study mayn't demonstrate the method.",
        "The study mayn’t demonstrate the method.",
    ),
)
def test_humanizer_preflight_expands_remaining_negative_bridge_contractions(
    attribution: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(attribution,),
        numbered_items=(),
        used_fact_ids=(),
    )
    client = RecordingModelClient(response=_response(attribution))

    with pytest.raises(
        SectionHumanizationError, match="SOURCE_ATTRIBUTION_FORBIDDEN"
    ):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            client,
            word_target=len(attribution.removesuffix(".").split()),
        )
    assert client.prompts == []


def test_humanizer_does_not_treat_report_as_attribution_in_technical_context(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    paragraph = "The report generator validates the system."
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    result = _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(paragraph)),
        word_target=6,
    )

    assert result == section


@pytest.mark.parametrize(
    "paragraph",
    (
        "The report from the controller remains bounded.",
        "The findings from validation remain bounded.",
        "The research module validates the controller.",
        "The paper feed mechanism validates the controller.",
    ),
)
def test_humanizer_allows_non_attribution_source_nouns_in_technical_context(
    paragraph: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(paragraph,),
        numbered_items=(),
        used_fact_ids=(),
    )

    result = _humanize(
        section,
        conclusion_schema,
        report_validation_context,
        entity_recognizer,
        RecordingModelClient(response=_response(paragraph)),
        word_target=len(paragraph.removesuffix(".").split()),
    )

    assert result == section


@pytest.mark.parametrize(
    ("original", "rewritten", "recognized", "expected_code"),
    (
        (
            "Northbridge Systems validates the controller.",
            "Northbridge validates the controller.",
            ("Northbridge",),
            "ORGANIZATION_NAME_CHANGED",
        ),
        (
            "Northbridge Systems validates the controller.",
            "Northbridge Systems and Meridian Labs validate the controller.",
            ("Northbridge Systems", "Meridian Labs"),
            "ORGANIZATION_NAME_CHANGED",
        ),
    ),
)
def test_humanizer_preserves_the_exact_primary_organization_and_adds_no_others(
    original: str,
    rewritten: str,
    recognized: tuple[str, ...],
    expected_code: str,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=(original,),
        numbered_items=(),
        used_fact_ids=(),
    )
    with pytest.raises(SectionHumanizationError, match=expected_code):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            FakeEntityRecognizer(orgs=recognized),
            RecordingModelClient(response=_response(rewritten)),
            word_target=5 if "and" not in rewritten else 8,
        )


@pytest.mark.parametrize(
    "variant",
    (
        "NORTHBRIDGE SYSTEMS",
        "NorthBridge Systems",
        "Ｎｏｒｔｈｂｒｉｄｇｅ Ｓｙｓｔｅｍｓ",
    ),
)
def test_humanizer_rejects_normalized_primary_organization_surface_variants(
    variant: str,
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    rewritten = f"{variant} validates the controller."

    with pytest.raises(SectionHumanizationError, match="ORGANIZATION_NAME_CHANGED"):
        _humanize(
            conclusion_section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=3 if variant.startswith("Ｎ") else 5,
        )


def test_humanizer_rejects_added_variant_when_exact_organization_is_preserved(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=("Northbridge Systems validates the controller.",),
        numbered_items=(),
        used_fact_ids=(),
    )
    rewritten = (
        "Northbridge Systems validates the controller; "
        "NORTHBRIDGE SYSTEMS stores records."
    )

    with pytest.raises(SectionHumanizationError, match="ORGANIZATION_NAME_CHANGED"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=_response(rewritten)),
            word_target=9,
        )


def test_humanizer_runs_authoritative_section_validation_after_rewrite(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    section = ConclusionSection(
        section_title="Conclusion",
        paragraphs=("The controller validates the system.",),
        numbered_items=("Bounded validation remains.",),
        used_fact_ids=(),
    )
    with pytest.raises(SectionHumanizationError, match="NUMBERING_FORBIDDEN"):
        _humanize(
            section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(
                response=_response(
                    "The controller validates the system.",
                    numbered_items=["1. The controller validates the system."],
                )
            ),
            word_target=10,
        )


def test_humanizer_checks_organizations_inside_nested_table_content(
    report_validation_context: ReportValidationContext,
) -> None:
    repo_root = Path(__file__).parents[2]
    schema = json.loads(
        (repo_root / "assets/prompts/schemas/background-goals.schema.json").read_text(
            encoding="utf-8"
        )
    )
    required_table_strategy = (
        report_validation_context.strategies.goal_presentation.model_copy(
            update={"table_mode": "required", "table_count": 1}
        )
    )
    context = report_validation_context.model_copy(
        update={
            "strategies": report_validation_context.strategies.model_copy(
                update={"goal_presentation": required_table_strategy}
            )
        }
    )
    section = BackgroundGoalsSection(
        section_title="Background and Goals",
        paragraphs=("Northbridge Systems validates the controller.",),
        numbered_items=(),
        used_fact_ids=(),
        goals=("Validation remains bounded.",),
        table=StructuredTable(
            headers=("Area", "Status"),
            rows=(("Controller", "Validated"),),
        ),
    )
    client = RecordingModelClient(
        response={
            "section_title": "Background and Goals",
            "paragraphs": ["Northbridge Systems validates the controller."],
            "numbered_items": [],
            "used_fact_ids": [],
            "goals": ["Validation remains bounded."],
            "table": {
                "headers": ["Area", "Status"],
                "rows": [["Meridian Labs", "Validated"]],
            },
        }
    )

    with pytest.raises(SectionHumanizationError, match="ORGANIZATION_NAME_CHANGED"):
        humanize_section(
            "background_goals",
            section,
            schema=schema,
            selected_language="English",
            primary_organization="Northbridge Systems",
            allowed_fact_ids=(),
            allowed_quantitative_claims=(),
            word_target=13,
            model_client=client,
            validation_context=context,
            entity_recognizer=FakeEntityRecognizer(orgs=("Meridian Labs",)),
        )


def test_humanizer_wraps_model_and_type_failures_in_one_error_type(
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    with pytest.raises(SectionHumanizationError, match="MODEL_RESPONSE_INVALID"):
        _humanize(
            conclusion_section,
            conclusion_schema,
            report_validation_context,
            entity_recognizer,
            RecordingModelClient(response=["not", "an", "object"]),
        )


def test_humanizer_wraps_unknown_section_name_with_stable_error_code(
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    with pytest.raises(SectionHumanizationError, match="SECTION_NAME_INVALID"):
        humanize_section(
            "unknown_section",
            conclusion_section,
            schema=conclusion_schema,
            selected_language="English",
            primary_organization="Northbridge Systems",
            allowed_fact_ids=(),
            allowed_quantitative_claims=(),
            word_target=5,
            model_client=RecordingModelClient(response=_response()),
            validation_context=report_validation_context,
            entity_recognizer=entity_recognizer,
        )


def test_humanizer_wraps_model_invocation_exception_with_stable_error_code(
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    with pytest.raises(
        SectionHumanizationError, match="MODEL_INVOCATION_FAILED"
    ):
        humanize_section(
            "conclusion",
            conclusion_section,
            schema=conclusion_schema,
            selected_language="English",
            primary_organization="Northbridge Systems",
            allowed_fact_ids=(),
            allowed_quantitative_claims=(),
            word_target=5,
            model_client=RaisingModelClient(),
            validation_context=report_validation_context,
            entity_recognizer=entity_recognizer,
        )


def test_humanizer_wraps_entity_recognizer_exception_with_stable_error_code(
    conclusion_section: ConclusionSection,
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
) -> None:
    with pytest.raises(
        SectionHumanizationError, match="ENTITY_RECOGNITION_FAILED"
    ):
        humanize_section(
            "conclusion",
            conclusion_section,
            schema=conclusion_schema,
            selected_language="English",
            primary_organization="Northbridge Systems",
            allowed_fact_ids=(),
            allowed_quantitative_claims=(),
            word_target=5,
            model_client=RecordingModelClient(response=_response()),
            validation_context=report_validation_context,
            entity_recognizer=RaisingEntityRecognizer(),
        )


def test_humanizer_wraps_section_type_mismatch_with_stable_error_code(
    conclusion_schema: dict[str, object],
    report_validation_context: ReportValidationContext,
    entity_recognizer: EntityRecognizer,
) -> None:
    wrong_type = BackgroundGoalsSection(
        section_title="Background and Goals",
        paragraphs=("The controller validates the system.",),
        numbered_items=(),
        used_fact_ids=(),
        goals=("Validation remains bounded.",),
        table=None,
    )

    with pytest.raises(SectionHumanizationError, match="SECTION_TYPE_MISMATCH"):
        humanize_section(
            "conclusion",
            wrong_type,
            schema=conclusion_schema,
            selected_language="English",
            primary_organization="Northbridge Systems",
            allowed_fact_ids=(),
            allowed_quantitative_claims=(),
            word_target=5,
            model_client=RecordingModelClient(response=_response()),
            validation_context=report_validation_context,
            entity_recognizer=entity_recognizer,
        )
