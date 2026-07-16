from pathlib import Path

import pytest
from pydantic import ValidationError

from project_report.models.input import ReportRequest, WordBudget
from project_report.nlp.entities import DetectedEntity, EntityRecognizer
from project_report.paper.models import (
    ProhibitedPaperMetadata,
    TechnicalFact,
    TechnicalFacts,
)
from project_report.report.models import (
    BackgroundGoalsSection,
    ConclusionSection,
    ExecutiveSummarySection,
    OutcomesSection,
    ReportIR,
    StructuredTable,
    TechnicalSolutionSection,
)
from project_report.report import generate as report_generate
from project_report.report import validate as report_validate
from project_report.report.validate import (
    ReportValidationContext,
    quantitative_tokens,
    validate_report_ir as _validate_report_ir_impl,
    validate_section,
    validate_visible_text,
    word_target_bounds,
)
from project_report.report.word_count import (
    count_english_words,
    count_report_words,
    count_section_words,
    count_team_words,
)
from project_report.team.build import TeamComposition, TeamMember
from project_report.writing_strategy.models import (
    WritingStrategy,
    WritingStrategySelection,
)


_KNOWN_EXTERNAL_ORGANIZATIONS = (
    "Eastlake Research Institutes",
    "Eastlake Research Institute",
    "Regional Energy Agencies",
    "Regional Energy Agency",
    "Northbridge Systems Europe",
    "Open Science Foundation",
    "Grid Safety Association",
    "Acme Corporation",
    "IBM Research",
    "Google Cloud",
    "Northbridge Labs",
    "Acme Labs",
    "UNESCO",
    "Google",
    "NASA",
    "Acme",
)


class FakeEntityRecognizer:
    def __init__(
        self,
        entities: tuple[tuple[str, str], ...] = (),
    ) -> None:
        self._entities = entities

    def recognize(self, text: str) -> tuple[DetectedEntity, ...]:
        entities: list[DetectedEntity] = []
        for entity_text, label in self._entities:
            start = text.find(entity_text)
            if start >= 0:
                entities.append(
                    DetectedEntity(
                        text=entity_text,
                        label=label,
                        start=start,
                        end=start + len(entity_text),
                    )
                )
        return tuple(entities)


def _default_entity_recognizer() -> EntityRecognizer:
    return FakeEntityRecognizer(
        tuple((organization, "ORG") for organization in _KNOWN_EXTERNAL_ORGANIZATIONS)
    )


def validate_report_ir(
    report: ReportIR,
    context: ReportValidationContext,
    entity_recognizer: EntityRecognizer | None = None,
):
    return _validate_report_ir_impl(
        report,
        context=context,
        entity_recognizer=entity_recognizer or _default_entity_recognizer(),
    )


def _strategy(
    *,
    strategy_id: str = "technical_solution_001",
    table_mode: str = "forbidden",
    table_count: int = 0,
    numbering_mode: str = "forbidden",
) -> WritingStrategy:
    return WritingStrategy(
        strategy_id=strategy_id,
        source_node="17683823302440",
        source_index=1,
        prompt_instruction="Use a continuous technical flow.",
        table_mode=table_mode,
        table_count=table_count,
        numbering_mode=numbering_mode,
        structure_family="continuous_flow",
    )


def _request(organization: str = "Northbridge Systems") -> ReportRequest:
    return ReportRequest(
        name="Iris Vale",
        organization=organization,
        position="Research Lead",
        work_content="Applied research and system validation.",
        team_position=1,
        total_words=120,
        pdf_path=Path("paper.pdf"),
    )


def _team(organization: str = "Northbridge Systems") -> TeamComposition:
    return TeamComposition(
        organization=organization,
        role_required=True,
        members=(
            TeamMember(
                full_name="Iris Vale",
                organization=organization,
                role="Research Lead",
                responsibilities="Applied research and system validation.",
            ),
        ),
    )


def _report(organization: str = "Northbridge Systems") -> ReportIR:
    return ReportIR(
        document_title="Reliable Validation Architecture",
        subtitle=None,
        executive_summary=ExecutiveSummarySection(
            document_title="Reliable Validation Architecture",
            section_title="Executive Summary",
            paragraphs=(f"{organization} applies a reliable validation architecture.",),
        ),
        background_goals=BackgroundGoalsSection(
            section_title="Background and Goals",
            paragraphs=("Operational complexity requires controlled validation.",),
            goals=("Separate validation concerns from deployment concerns.",),
        ),
        team=_team(organization),
        technical_solution=TechnicalSolutionSection(
            section_title="Technical Solution",
            paragraphs=("The system isolates validation from deployment.",),
            modules=("Validation Layer",),
            table=None,
        ),
        outcomes=OutcomesSection(
            section_title="Outcomes",
            paragraphs=("The architecture supports repeatable operational review.",),
            outcomes=("Clearer validation boundaries",),
            table=None,
        ),
        conclusion=ConclusionSection(
            section_title="Conclusion",
            paragraphs=("The bounded architecture supports responsible reuse.",),
        ),
    )


def _context(organization: str = "Northbridge Systems") -> ReportValidationContext:
    strategy = _strategy()
    return ReportValidationContext(
        request=_request(organization),
        word_budget=WordBudget(
            total=120,
            executive_summary=20,
            background_goals=30,
            team=10,
            technical_solution=30,
            outcomes=20,
            conclusion=10,
        ),
        strategies=WritingStrategySelection(
            background_goal=strategy,
            goal_presentation=strategy,
            technical_solution=strategy,
            outcomes=strategy,
        ),
        allowed_fact_ids=frozenset({"fact-001"}),
        allowed_language_exemptions=(
            "Reliable Validation Architecture",
            "Executive Summary",
            "Technical Solution",
            "Validation Layer",
            "Research Lead",
        ),
        allowed_quantitative_claims=("12 percent",),
    )


def test_frozen_authority_context_uses_only_frozen_paper_inputs() -> None:
    prohibited = ProhibitedPaperMetadata(
        paper_title=None,
        authors=(),
        affiliations=(),
        organizations=(
            "Eastlake Research Institute",
            "  Eastlake   Research Institute  ",
        ),
        doi=None,
        publication_details=(),
        dates=(),
        references_citations=(),
        patents_ip_identifiers=(),
        formulas_equations=(),
        figure_table_content_captions=(),
    )
    technical_facts = TechnicalFacts(
        facts=(
            TechnicalFact(
                fact_id="fact-range",
                category="measurable_findings",
                statement="The supported range is 3–5 ms at 12kg·m/s².",
                source_pages=(2,),
                confidence=1.0,
                allowed_for_report=True,
            ),
            TechnicalFact(
                fact_id="fact-improvement",
                category="measurable_findings",
                statement="The result improves by twelve percent.",
                source_pages=(1,),
                confidence=1.0,
                allowed_for_report=True,
            ),
        ),
        technical_terms=(
            "Spectral Boundary Mapper",
            "Finite Element Analysis",
            "  Finite   Element Analysis  ",
        ),
        prohibited=prohibited,
    )
    base = _context()

    context = report_generate.validation_context_from_frozen_inputs(
        request=base.request,
        budget=base.word_budget,
        strategies=base.strategies,
        technical_facts=technical_facts,
    )

    assert context.allowed_fact_ids == frozenset(
        {"fact-improvement", "fact-range"}
    )
    assert context.allowed_quantitative_claims == (
        "12 percent",
        "12kg·m/s²",
        "3-5 ms",
    )
    assert context.allowed_technical_terms == (
        "Finite Element Analysis",
        "Spectral Boundary Mapper",
    )
    assert context.forbidden_source_fragments == (
        "Eastlake Research Institute",
    )
    assert context.technical_facts is technical_facts
    assert context.allowed_person_names == ()
    assert context.allowed_language_exemptions == ()


def test_frozen_authority_accepts_exact_term_fact_id_and_complete_quantity() -> None:
    base = _context()
    technical_facts = TechnicalFacts(
        facts=(
            TechnicalFact(
                fact_id="fact-range",
                category="measurable_findings",
                statement=(
                    "Finite Element Analysis supports a measured range of 3–5 ms."
                ),
                source_pages=(1,),
                confidence=1.0,
                allowed_for_report=True,
            ),
        ),
        technical_terms=("Finite Element Analysis",),
        prohibited=ProhibitedPaperMetadata(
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
    context = report_generate.validation_context_from_frozen_inputs(
        request=base.request,
        budget=base.word_budget,
        strategies=base.strategies,
        technical_facts=technical_facts,
    )
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={
                    "paragraphs": (
                        "Finite Element Analysis supports the 3–5 ms range.",
                    ),
                    "used_fact_ids": ("fact-range",),
                }
            )
        }
    )

    result = validate_report_ir(
        report,
        context=context,
        entity_recognizer=FakeEntityRecognizer(
            entities=(("Finite Element Analysis", "PRODUCT"),)
        ),
    )

    assert "FACT_ID_NOT_ALLOWED" not in result.error_codes
    assert "QUANTIFICATION_NOT_ALLOWED" not in result.error_codes
    assert "ORGANIZATION_NAME_CHANGED" not in result.error_codes


def test_frozen_authority_rejects_prohibited_organizations_in_visible_fields() -> None:
    base = _context()
    technical_facts = TechnicalFacts(
        facts=(),
        technical_terms=("Finite Element Analysis",),
        prohibited=ProhibitedPaperMetadata(
            paper_title=None,
            authors=(),
            affiliations=(),
            organizations=("Eastlake Research Institute",),
            doi=None,
            publication_details=(),
            dates=(),
            references_citations=(),
            patents_ip_identifiers=(),
            formulas_equations=(),
            figure_table_content_captions=(),
        ),
    )
    context = report_generate.validation_context_from_frozen_inputs(
        request=base.request,
        budget=base.word_budget,
        strategies=base.strategies,
        technical_facts=technical_facts,
    )
    report = _report().model_copy(
        update={"document_title": "Eastlake Research Institute Validation"}
    )

    result = validate_report_ir(
        report,
        context=context,
        entity_recognizer=FakeEntityRecognizer(
            entities=(("Eastlake Research Institute", "ORG"),)
        ),
    )

    assert "PROHIBITED_SOURCE_CONTENT" in result.error_codes


@pytest.mark.parametrize(
    ("organization", "technical_term"),
    (
        (
            "Eastlake Research Institute",
            "\uff25\uff41\uff53\uff54\uff4c\uff41\uff4b\uff45 Research Institute",
        ),
        ("Caf\u00e9 Systems", "Cafe\u0301 Systems"),
    ),
)
def test_frozen_authority_excludes_nfkc_equivalent_organization_terms(
    organization: str,
    technical_term: str,
) -> None:
    base = _context()
    technical_facts = TechnicalFacts(
        facts=(),
        technical_terms=(technical_term,),
        prohibited=ProhibitedPaperMetadata(
            paper_title=None,
            authors=(),
            affiliations=(),
            organizations=(organization,),
            doi=None,
            publication_details=(),
            dates=(),
            references_citations=(),
            patents_ip_identifiers=(),
            formulas_equations=(),
            figure_table_content_captions=(),
        ),
    )

    context = report_generate.validation_context_from_frozen_inputs(
        request=base.request,
        budget=base.word_budget,
        strategies=base.strategies,
        technical_facts=technical_facts,
    )

    assert context.allowed_technical_terms == ()
    assert context.forbidden_source_fragments == (organization,)


@pytest.fixture()
def sample_table() -> StructuredTable:
    return StructuredTable(
        headers=("Module", "Purpose"),
        rows=(("Validation Layer", "Isolate checks"),),
    )


def test_report_ir_is_frozen_and_contains_no_presentation_fields() -> None:
    report = _report()
    forbidden = {
        "palette",
        "font",
        "page_layout",
        "columns",
        "margins",
        "typst",
        "html",
        "css",
    }

    assert forbidden.isdisjoint(ReportIR.model_fields)
    assert forbidden.isdisjoint(TechnicalSolutionSection.model_fields)
    with pytest.raises(ValidationError):
        report.document_title = "Changed"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        TechnicalSolutionSection(
            section_title="Technical Solution",
            paragraphs=("Bounded content.",),
            modules=("Validation",),
            table=None,
            palette="blue",
        )


def test_executive_summary_runtime_contract_requires_nonempty_document_title() -> None:
    with pytest.raises(ValidationError, match="document_title"):
        ExecutiveSummarySection(
            document_title=None,
            section_title="Executive Summary",
            paragraphs=("Bounded validation content.",),
        )


def test_reused_team_models_reject_presentation_fields_transitively() -> None:
    with pytest.raises(ValidationError):
        TeamComposition.model_validate(
            {
                "organization": "Northbridge Systems",
                "role_required": False,
                "members": [],
                "palette": "blue",
            }
        )


def test_structured_table_rejects_rows_with_wrong_width() -> None:
    with pytest.raises(ValidationError, match="same number of cells"):
        StructuredTable(headers=("A", "B"), rows=(("only one",),))


def test_forbidden_table_is_rejected(sample_table: StructuredTable) -> None:
    section = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("The system isolates validation from deployment.",),
        modules=("Validation Layer",),
        table=sample_table,
    )

    result = validate_section(section, strategy=_strategy(), word_target=8)

    assert "TABLE_FORBIDDEN" in result.error_codes


def test_required_table_and_numbering_are_enforced() -> None:
    section = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("Validation remains bounded and reviewable.",),
        modules=("Validation Layer",),
        table=None,
    )
    strategy = _strategy(
        table_mode="required",
        table_count=1,
        numbering_mode="required",
    )

    result = validate_section(section, strategy=strategy, word_target=7)

    assert {"TABLE_REQUIRED", "NUMBERING_REQUIRED"} <= set(result.error_codes)


def test_forbidden_numbering_is_rejected() -> None:
    section = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("Validation remains bounded and reviewable.",),
        modules=("Validation Layer",),
        numbered_items=("Inspect the input", "Verify the result"),
        table=None,
    )

    result = validate_section(section, strategy=_strategy(), word_target=12)

    assert "NUMBERING_FORBIDDEN" in result.error_codes


def test_numbering_cannot_be_hidden_inside_paragraph_text() -> None:
    section = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("1. Inspect the input boundary before validation.",),
        modules=("Validation Layer",),
        table=None,
    )

    result = validate_section(section, strategy=_strategy(), word_target=9)

    assert "NUMBERING_FORBIDDEN" in result.error_codes


@pytest.mark.parametrize(
    "paragraph",
    (
        "Introductory narrative.\n1. Hidden numbered step.",
        "Introductory narrative.\na) Hidden lettered step.",
        "Introductory narrative.\n(1) Hidden parenthesized step.",
    ),
)
def test_numbering_detection_covers_common_multiline_forms(paragraph: str) -> None:
    section = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=(paragraph,),
        modules=("Validation Layer",),
        table=None,
    )

    result = validate_section(section, strategy=_strategy(), word_target=12)

    assert "NUMBERING_FORBIDDEN" in result.error_codes


def test_word_target_uses_exact_five_percent_tolerance() -> None:
    within = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("word " * 95,),
        modules=(),
        table=None,
    )
    below = within.model_copy(update={"paragraphs": ("word " * 94,)})
    above = within.model_copy(update={"paragraphs": ("word " * 106,)})

    assert "WORD_COUNT_LOW" not in validate_section(
        within, strategy=_strategy(), word_target=100
    ).error_codes
    assert "WORD_COUNT_LOW" in validate_section(
        below, strategy=_strategy(), word_target=100
    ).error_codes
    assert "WORD_COUNT_HIGH" in validate_section(
        above, strategy=_strategy(), word_target=100
    ).error_codes


def test_word_target_bounds_use_exact_integer_arithmetic_for_large_targets() -> None:
    target = 10_000_000_000_000_001

    assert word_target_bounds(target) == (
        9_500_000_000_000_001,
        10_500_000_000_000_001,
    )


def test_word_count_handles_contractions_hyphens_and_structured_content(
    sample_table: StructuredTable,
) -> None:
    assert count_english_words("A human-authored report doesn't pad results.") == 6
    section = TechnicalSolutionSection(
        section_title="Technical Solution",
        paragraphs=("A bounded method works.",),
        modules=("Validation Layer",),
        numbered_items=("Review output",),
        table=sample_table,
    )

    assert count_section_words(section) == 14


def test_report_word_count_includes_team_body_without_metadata_duplication() -> None:
    report = _report()

    assert count_team_words(report.team) == 9
    assert count_report_words(report) == sum(
        count_section_words(section)
        for section in (
            report.executive_summary,
            report.background_goals,
            report.technical_solution,
            report.outcomes,
            report.conclusion,
        )
    ) + count_team_words(report.team)


def test_company_name_must_match_exactly() -> None:
    result = validate_report_ir(_report("Northbridge System"), context=_context())

    assert "ORGANIZATION_NAME_CHANGED" in result.error_codes


def test_report_validation_requires_an_injected_entity_recognizer() -> None:
    with pytest.raises(TypeError, match="entity_recognizer"):
        _validate_report_ir_impl(_report(), context=_context())  # type: ignore[call-arg]


def test_company_name_variant_in_visible_text_is_rejected_even_when_team_is_exact() -> None:
    report = _report().model_copy(
        update={
            "executive_summary": ExecutiveSummarySection(
                document_title="Reliable Validation Architecture",
                section_title="Executive Summary",
                paragraphs=("Northbridge System applies a validation architecture.",),
            )
        }
    )

    result = validate_report_ir(report, context=_context())

    assert "ORGANIZATION_NAME_CHANGED" in result.error_codes


@pytest.mark.parametrize(
    "sentence",
    (
        "The provider is Northbridge Systems.",
        "Northbridge Systems' validation architecture is bounded.",
    ),
)
def test_exact_company_name_allows_sentence_punctuation_and_possessive_use(
    sentence: str,
) -> None:
    report = _report().model_copy(
        update={
            "executive_summary": ExecutiveSummarySection(
                document_title="Reliable Validation Architecture",
                section_title="Executive Summary",
                paragraphs=(sentence,),
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" not in validate_report_ir(
        report, context=_context()
    ).error_codes


def test_short_company_name_prefix_is_still_locked() -> None:
    report = _report("IBM Research").model_copy(
        update={
            "executive_summary": ExecutiveSummarySection(
                document_title="Reliable Validation Architecture",
                section_title="Executive Summary",
                paragraphs=("IBM Labs applies a validation architecture.",),
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report, context=_context("IBM Research")
    ).error_codes


def test_additional_organization_is_rejected() -> None:
    report = _report().model_copy(
        update={
            "outcomes": _report().outcomes.model_copy(
                update={"paragraphs": ("Acme Corporation supplies the result.",)}
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report, context=_context()
    ).error_codes


@pytest.mark.parametrize(
    "additional_entity",
    (
        "Google supplies the result.",
        "Acme validates the output.",
        "IBM Research supports the review.",
        "Google collaborates on validation.",
        "Acme contributes the method.",
        "IBM Research publishes the result.",
        "The team forms a partnership with Google.",
        "Google advises the team.",
        "The system integrates Google Cloud.",
    ),
)
def test_visible_organization_rejects_bare_additional_entities(
    additional_entity: str,
) -> None:
    report = _report().model_copy(
        update={
            "outcomes": _report().outcomes.model_copy(
                update={"paragraphs": (additional_entity,)}
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report, context=_context()
    ).error_codes


@pytest.mark.parametrize(
    "allowed_entity_text",
    (
        "Iris Vale validates the output for Northbridge Systems.",
        "The Validation Layer isolates bounded checks.",
    ),
)
def test_visible_organization_allows_team_and_structural_entities(
    allowed_entity_text: str,
) -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": (allowed_entity_text,)}
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" not in validate_report_ir(
        report, context=_context()
    ).error_codes


def test_visible_organization_allowlist_handles_team_members_without_roles() -> None:
    member = _team().members[0].model_copy(update={"role": None})
    report = _report().model_copy(
        update={
            "team": _team().model_copy(
                update={"role_required": False, "members": (member,)}
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" not in validate_report_ir(
        report, context=_context()
    ).error_codes


@pytest.mark.parametrize("self_authorizing_field", ("module", "title", "header"))
def test_generated_structural_fields_cannot_authorize_organizations(
    self_authorizing_field: str,
) -> None:
    report = _report()
    technical_solution = report.technical_solution.model_copy(
        update={"paragraphs": ("Google supports the method.",)}
    )
    if self_authorizing_field == "module":
        technical_solution = technical_solution.model_copy(
            update={"modules": ("Google",)}
        )
    elif self_authorizing_field == "title":
        technical_solution = technical_solution.model_copy(
            update={"section_title": "Google"}
        )
    else:
        technical_solution = technical_solution.model_copy(
            update={
                "table": StructuredTable(
                    headers=("Google",),
                    rows=(("Bounded value",),),
                )
            }
        )
    report = report.model_copy(update={"technical_solution": technical_solution})

    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report, context=_context()
    ).error_codes


def test_generated_team_role_cannot_authorize_an_organization() -> None:
    member = _team().members[0].model_copy(update={"role": "Google"})
    report = _report().model_copy(
        update={
            "team": _team().model_copy(update={"members": (member,)}),
            "outcomes": _report().outcomes.model_copy(
                update={"paragraphs": ("Google supports the method.",)}
            ),
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report, context=_context()
    ).error_codes


def test_candidate_team_name_cannot_authorize_itself_or_body_references() -> None:
    member = _team().members[0].model_copy(update={"full_name": "Google"})
    report = _report().model_copy(
        update={
            "team": _team().model_copy(update={"members": (member,)}),
            "outcomes": _report().outcomes.model_copy(
                update={"paragraphs": ("Google validates the method.",)}
            ),
        }
    )

    result = validate_report_ir(
        report,
        context=_context(),
        entity_recognizer=FakeEntityRecognizer(
            entities=(("Google", "PERSON"),)
        ),
    )

    assert "PERSON_NAME_CHANGED" in result.error_codes
    assert "ORGANIZATION_NAME_CHANGED" in result.error_codes


def test_candidate_team_name_must_preserve_exact_frozen_spelling() -> None:
    member = _team().members[0].model_copy(update={"full_name": "iris vale"})
    report = _report().model_copy(
        update={"team": _team().model_copy(update={"members": (member,)})}
    )

    assert "PERSON_NAME_CHANGED" in validate_report_ir(
        report,
        context=_context(),
        entity_recognizer=FakeEntityRecognizer(),
    ).error_codes


def test_report_validation_context_exposes_independent_frozen_person_names() -> None:
    context = _context().model_copy(
        update={"allowed_person_names": ("Avery Cole",)}
    )

    assert "allowed_person_names" in ReportValidationContext.model_fields
    assert context.allowed_person_names == ("Avery Cole",)


def test_report_validation_context_exposes_explicit_language_exemptions() -> None:
    context = _context().model_copy(
        update={"allowed_language_exemptions": ("Executive Summary",)}
    )

    assert "allowed_language_exemptions" in ReportValidationContext.model_fields
    assert context.allowed_language_exemptions == ("Executive Summary",)


def test_external_frozen_person_name_authorizes_team_and_person_entity() -> None:
    member = _team().members[0].model_copy(update={"full_name": "Avery Cole"})
    report = _report().model_copy(
        update={
            "team": _team().model_copy(update={"members": (member,)}),
            "outcomes": _report().outcomes.model_copy(
                update={"paragraphs": ("Avery Cole validates the method.",)}
            ),
        }
    )
    result = validate_report_ir(
        report,
        context=_context().model_copy(
            update={"allowed_person_names": ("Avery Cole",)}
        ),
        entity_recognizer=FakeEntityRecognizer(
            entities=(("Avery Cole", "PERSON"),)
        ),
    )

    assert "PERSON_NAME_CHANGED" not in result.error_codes
    assert "ORGANIZATION_NAME_CHANGED" not in result.error_codes


@pytest.mark.parametrize(
    "additional_entity",
    (
        "Eastlake Research Institute supplies the method.",
        "Acme Labs validates the output.",
        "Regional Energy Agency funds the work.",
        "Open Science Foundation sponsors the review.",
        "Grid Safety Association provides guidance.",
        "NASA provides validation support.",
        "Eastlake Research Institute coordinates review.",
        "UNESCO coordinates validation support.",
        "NASA’s model supports review.",
        "Northbridge Systems Europe validates the output.",
        "Eastlake Research Institutes supply the method.",
        "The Open Science Foundation supports the review.",
        "Regional Energy Agencies fund the work.",
        "The Open Science Foundation, an independent body, supports the review.",
        "NASA, an external agency, supports the review.",
    ),
)
def test_visible_organization_allowlist_rejects_explicit_additional_entities(
    additional_entity: str,
) -> None:
    report = _report().model_copy(
        update={
            "outcomes": _report().outcomes.model_copy(
                update={"paragraphs": (additional_entity,)}
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report, context=_context()
    ).error_codes


def test_visible_organization_rejects_extension_of_single_token_primary_name() -> None:
    report = _report("Northbridge").model_copy(
        update={
            "executive_summary": ExecutiveSummarySection(
                document_title="Reliable Validation Architecture",
                section_title="Executive Summary",
                paragraphs=("Northbridge Labs validates the output.",),
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report, context=_context("Northbridge")
    ).error_codes


@pytest.mark.parametrize(
    ("organization", "visible_text"),
    (
        (
            "Northbridge Systems, Inc.",
            "Northbridge Systems, Inc.'s validation architecture is bounded.",
        ),
        ("NASA", "NASA's validation architecture is bounded."),
    ),
)
def test_visible_organization_allows_exact_punctuation_possessive_and_acronym(
    organization: str,
    visible_text: str,
) -> None:
    report = _report(organization).model_copy(
        update={
            "executive_summary": ExecutiveSummarySection(
                document_title="Reliable Validation Architecture",
                section_title="Executive Summary",
                paragraphs=(visible_text,),
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" not in validate_report_ir(
        report, context=_context(organization)
    ).error_codes


@pytest.mark.parametrize(
    ("technical_text", "allowed_technical_terms"),
    (
        ("Control Systems isolate validation faults.", ()),
        ("The Validation Group reviews output.", ()),
        ("The Laboratory Systems remain bounded.", ()),
        (
            "The Validation Laboratory, a bounded environment, isolates faults.",
            ("The Validation Laboratory",),
        ),
        (
            "A Validation Laboratory, a bounded environment, isolates faults.",
            ("A Validation Laboratory",),
        ),
        (
            "Apex Validation Laboratory, a bounded environment, isolates faults.",
            ("Apex Validation Laboratory",),
        ),
        ("Machine Learning supports automation.", ()),
        ("Linear Regression supports the method.", ()),
        ("Artificial Intelligence supports automation.", ()),
        ("Bayesian Optimization supports the method.", ()),
    ),
)
def test_organization_detection_avoids_technical_suffix_false_positives(
    technical_text: str,
    allowed_technical_terms: tuple[str, ...],
) -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": (technical_text,)}
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" not in validate_report_ir(
        report,
        context=_context().model_copy(
            update={"allowed_technical_terms": allowed_technical_terms}
        ),
    ).error_codes


def test_unfrozen_control_lab_cannot_use_a_hardcoded_technical_exception() -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={
                    "paragraphs": (
                        "Control Lab, the organization supports validation.",
                    )
                }
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report,
        context=_context(),
        entity_recognizer=FakeEntityRecognizer(),
    ).error_codes


@pytest.mark.parametrize(
    "additional_entity",
    (
        "Google wrote the report.",
        "Google can advise the team.",
        "The system chose Google Cloud.",
    ),
)
def test_organization_detection_is_independent_of_adjacent_verb_shape(
    additional_entity: str,
) -> None:
    report = _report().model_copy(
        update={
            "outcomes": _report().outcomes.model_copy(
                update={"paragraphs": (additional_entity,)}
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report,
        context=_context(),
        entity_recognizer=FakeEntityRecognizer(
            entities=(("Google Cloud", "PRODUCT"), ("Google", "ORG"))
        ),
    ).error_codes


@pytest.mark.parametrize(
    "technical_text",
    (
        "Finite Element Analysis supports validation.",
        "Predictive Maintenance improves reliability.",
        "Adaptive Control Module supports validation.",
        "Green fields support validation.",
        "May flowers bloom freely.",
    ),
)
def test_organization_detection_allows_semantic_technical_and_ordinary_phrases(
    technical_text: str,
) -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": (technical_text,)}
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" not in validate_report_ir(
        report, context=_context()
    ).error_codes


def test_frozen_technical_fact_can_authorize_a_title_case_technical_entity() -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={
                    "paragraphs": ("Spectral Boundary Mapper supports inference.",)
                }
            )
        }
    )
    technical_facts = _technical_facts_with_prohibited().model_copy(
        update={
            "facts": (
                TechnicalFact(
                    fact_id="fact-spectral-mapper",
                    category="system_components",
                    statement="The Spectral Boundary Mapper isolates validation signals.",
                    source_pages=(1,),
                    confidence=1.0,
                    allowed_for_report=True,
                ),
            )
        }
    )

    assert "ORGANIZATION_NAME_CHANGED" not in validate_report_ir(
        report,
        context=_context().model_copy(
            update={
                "technical_facts": technical_facts,
                "allowed_technical_terms": ("Spectral Boundary Mapper",),
            }
        ),
        entity_recognizer=FakeEntityRecognizer(
            entities=(("Spectral Boundary Mapper", "PRODUCT"),)
        ),
    ).error_codes


def test_recognized_primary_organization_and_team_person_remain_authorized() -> None:
    recognizer = FakeEntityRecognizer(
        entities=(
            ("Northbridge Systems", "ORG"),
            ("Iris Vale", "PERSON"),
        )
    )

    assert "ORGANIZATION_NAME_CHANGED" not in validate_report_ir(
        _report(),
        context=_context(),
        entity_recognizer=recognizer,
    ).error_codes


def test_recognized_product_requires_an_exact_frozen_technical_term() -> None:
    base = _report()
    report = base.model_copy(
        update={
            "technical_solution": base.technical_solution.model_copy(
                update={"paragraphs": ("Boundary Mapper supports inference.",)}
            )
        }
    )
    recognizer = FakeEntityRecognizer(
        entities=(("Boundary Mapper", "PRODUCT"),)
    )

    assert "ORGANIZATION_NAME_CHANGED" in validate_report_ir(
        report,
        context=_context().model_copy(
            update={"allowed_technical_terms": ("Spectral Boundary Mapper",)}
        ),
        entity_recognizer=recognizer,
    ).error_codes


def test_report_rejects_dates_and_chinese() -> None:
    result = validate_visible_text("Updated in June 2025. 项目完成。")

    assert {"DATE_FORBIDDEN", "CHINESE_FORBIDDEN"} <= set(result.error_codes)


@pytest.mark.parametrize(
    "text",
    (
        "We validate the controller.",
        "You can inspect the result.",
        "They verify the boundary.",
        "Her role covers validation.",
    ),
)
def test_visible_text_rejects_personal_pronouns(text: str) -> None:
    assert "PERSONAL_PRONOUN_FORBIDDEN" in validate_visible_text(text).error_codes


@pytest.mark.parametrize(
    "text",
    (
        "The controller validates it.",
        "This architecture isolates the boundary.",
        "The method, which uses bounded checks, remains stable.",
    ),
)
def test_visible_text_allows_impersonal_references(text: str) -> None:
    assert "PERSONAL_PRONOUN_FORBIDDEN" not in validate_visible_text(text).error_codes


def test_visible_text_rejects_an_unsupported_selected_language() -> None:
    with pytest.raises(ValueError, match="English"):
        validate_visible_text(
            "The controller remains bounded.",
            output_language="French",
        )


@pytest.mark.parametrize("character", ("𠀀", "〇"))
def test_chinese_detection_covers_supplementary_ideographs(character: str) -> None:
    assert "CHINESE_FORBIDDEN" in validate_visible_text(character).error_codes


@pytest.mark.parametrize(
    "non_english_text",
    (
        "Проект проверяет систему.",
        "프로젝트 검증",
        "プロジェクト検証",
        "مشروع التحقق",
        "𐌰 validation",
    ),
)
def test_visible_text_rejects_non_latin_scripts(non_english_text: str) -> None:
    assert "NON_ENGLISH_SCRIPT_FORBIDDEN" in validate_visible_text(
        non_english_text
    ).error_codes


def test_visible_text_allows_latin_accents_symbols_and_technical_notation() -> None:
    result = validate_visible_text(
        "José García validates a naïve façade at 5 °C using the µs signal."
    )

    assert "NON_ENGLISH_SCRIPT_FORBIDDEN" not in result.error_codes


@pytest.mark.parametrize(
    "foreign_sentence",
    (
        "Le projet améliore la validation du système.",
        "El proyecto mejora la validación del sistema.",
        "Das Projekt verbessert die Validierung des Systems.",
    ),
)
def test_visible_text_rejects_non_english_latin_sentences(
    foreign_sentence: str,
) -> None:
    result = validate_visible_text(foreign_sentence)

    assert "NON_ENGLISH_TEXT_FORBIDDEN" in result.error_codes


def test_visible_text_allows_accented_person_names_in_english_prose() -> None:
    result = validate_visible_text(
        "José García validates the bounded system with the review team."
    )

    assert "NON_ENGLISH_TEXT_FORBIDDEN" not in result.error_codes


@pytest.mark.parametrize(
    "foreign_sentence",
    (
        "Il progetto migliora validazione, affidabilità e sicurezza.",
        "O projeto melhora validação, confiabilidade e segurança.",
        "Het project verbetert validatie en vermindert fouten.",
        "Projekt poprawia walidację i zmniejsza liczbę błędów.",
        "El sistema utiliza Machine Learning para mejorar the system.",
        "Sistemul îmbunătățește validarea și reduce erorile.",
        "Teknik sistem doğrulamayı geliştirir ve hataları azaltır.",
    ),
)
def test_visible_text_rejects_long_or_mixed_foreign_sentences(
    foreign_sentence: str,
) -> None:
    assert "NON_ENGLISH_TEXT_FORBIDDEN" in validate_visible_text(
        foreign_sentence
    ).error_codes


@pytest.mark.parametrize(
    "short_foreign_field",
    (
        "Résumé technique.",
        "Validación robusta.",
        "Projet technique fiable.",
    ),
)
def test_visible_text_rejects_short_foreign_output_fields(
    short_foreign_field: str,
) -> None:
    assert "NON_ENGLISH_TEXT_FORBIDDEN" in validate_visible_text(
        short_foreign_field
    ).error_codes


def test_visible_text_allows_uppercase_technical_abbreviations() -> None:
    result = validate_visible_text("LA, CE, and EST validate signals.")

    assert "NON_ENGLISH_TEXT_FORBIDDEN" not in result.error_codes


@pytest.mark.parametrize(
    "foreign_field",
    (
        "PROJET TECHNIQUE",
        "VALIDACION TECNICA",
        "Die casting mejora validación.",
        "Machine Learning proyecto técnico.",
    ),
)
def test_language_shortcuts_cannot_authorize_a_whole_foreign_field(
    foreign_field: str,
) -> None:
    assert "NON_ENGLISH_TEXT_FORBIDDEN" in validate_visible_text(
        foreign_field
    ).error_codes


@pytest.mark.parametrize(
    "foreign_field",
    (
        "Projet Validation",
        "Sistema Validation",
        "Proyecto Controller",
    ),
)
def test_unfrozen_title_case_technical_heads_do_not_exempt_short_foreign_text(
    foreign_field: str,
) -> None:
    assert "NON_ENGLISH_TEXT_FORBIDDEN" in validate_visible_text(
        foreign_field
    ).error_codes


@pytest.mark.parametrize(
    "unfrozen_technical_title",
    (
        "Predictive Maintenance",
        "Finite Element Analysis",
        "Machine Learning",
        "A Validation Laboratory",
    ),
)
def test_short_title_case_technical_terms_require_external_freezing(
    unfrozen_technical_title: str,
) -> None:
    assert "NON_ENGLISH_TEXT_FORBIDDEN" in validate_visible_text(
        unfrozen_technical_title
    ).error_codes


def test_exact_frozen_technical_term_exempts_only_its_visible_span() -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": ("Machine Learning",)}
            )
        }
    )

    assert "NON_ENGLISH_TEXT_FORBIDDEN" not in validate_report_ir(
        report,
        context=_context().model_copy(
            update={"allowed_technical_terms": ("Machine Learning",)}
        ),
    ).error_codes


def test_language_exemption_cannot_match_inside_a_larger_token() -> None:
    assert "NON_ENGLISH_TEXT_FORBIDDEN" in validate_visible_text(
        "Controller Validation",
        language_exemptions=("Control",),
    ).error_codes


@pytest.mark.parametrize(
    "technical_english",
    (
        "Neural Networks support inference.",
        "Finite Element Analysis supports validation.",
        "Predictive Maintenance improves reliability.",
        "Adaptive Control Module supports validation.",
        "Die casting improves validation reliability.",
    ),
)
def test_language_validation_allows_unlisted_english_technical_prose(
    technical_english: str,
) -> None:
    assert "NON_ENGLISH_TEXT_FORBIDDEN" not in validate_visible_text(
        technical_english
    ).error_codes


def test_report_language_validation_is_field_local() -> None:
    report = _report().model_copy(
        update={
            "outcomes": _report().outcomes.model_copy(
                update={
                    "paragraphs": ("IBM Research publishes results.",),
                }
            )
        }
    )

    assert "NON_ENGLISH_TEXT_FORBIDDEN" not in validate_report_ir(
        report, context=_context()
    ).error_codes


def test_report_rejects_short_foreign_title_field() -> None:
    report = _report().model_copy(
        update={
            "outcomes": _report().outcomes.model_copy(
                update={"section_title": "Résumé technique"}
            )
        }
    )

    assert "NON_ENGLISH_TEXT_FORBIDDEN" in validate_report_ir(
        report, context=_context()
    ).error_codes


def test_report_language_allows_frozen_original_name_and_organization() -> None:
    organization = "Société Générale"
    member = _team(organization).members[0].model_copy(
        update={"full_name": "José García"}
    )
    report = _report(organization).model_copy(
        update={
            "team": _team(organization).model_copy(update={"members": (member,)}),
            "executive_summary": _report(organization).executive_summary.model_copy(
                update={
                    "paragraphs": (
                        "Société Générale supports validation for José García.",
                    )
                }
            ),
        }
    )
    context = _context(organization).model_copy(
        update={
            "request": _context(organization).request.model_copy(
                update={"name": "José García"}
            )
        }
    )

    assert "NON_ENGLISH_TEXT_FORBIDDEN" not in validate_report_ir(
        report, context=context
    ).error_codes


def test_visible_text_allows_english_die_casting_terminology() -> None:
    result = validate_visible_text(
        "Die casting uses die tooling; die surfaces remain stable."
    )

    assert "NON_ENGLISH_TEXT_FORBIDDEN" not in result.error_codes


@pytest.mark.parametrize(
    "ordinary_text",
    (
        "The May controller validates permission before execution.",
        "The June valve isolates the pressure boundary.",
        "The spring mechanism absorbs transient movement.",
        "The controller uses a second channel.",
        "The signal propagates past the filter.",
        "Free will supports autonomous choice.",
        "The legal will governs distribution.",
    ),
)
def test_date_detection_avoids_common_technical_false_positives(
    ordinary_text: str,
) -> None:
    assert "DATE_FORBIDDEN" not in validate_visible_text(ordinary_text).error_codes


@pytest.mark.parametrize(
    "ordinary_will",
    (
        "Personal will shapes behavior.",
        "A valid will supports distribution.",
        "Human will supports autonomous choice.",
        "Will Smith supports validation.",
    ),
)
def test_future_modal_detection_allows_noun_and_name_will(
    ordinary_will: str,
) -> None:
    assert "DATE_FORBIDDEN" not in validate_visible_text(ordinary_will).error_codes


def test_future_modal_detection_rejects_shall() -> None:
    assert "DATE_FORBIDDEN" in validate_visible_text(
        "The system shall support validation."
    ).error_codes


@pytest.mark.parametrize(
    "temporal_text",
    (
        "Q1 defines the review target.",
        "The review happens tomorrow.",
        "The system is currently under review.",
        "The next phase expands validation.",
        "The result will be reviewed later.",
        "Updated status is available.",
        "Status updates are available.",
        "Configure the input, then deploy the service.",
        "The operations execute sequentially.",
        "The steps run in sequence.",
        "The schedule defines project milestones.",
        "In spring, deployment begins.",
        "The design uses a 6-month interval.",
        "The design uses a six-month interval.",
        "The review continues for six months.",
        "The review starts soon.",
        "The prior phase establishes control.",
        "Phase A isolates input.",
        "The process lasts thirteen months.",
        "The response is reviewed weekly.",
        "The future design supports reuse.",
        "The first phase establishes control.",
        "The review starts now.",
        "The review spans half a year.",
        "The response is reviewed biweekly.",
        "The first implementation phase establishes control.",
        "The review begins immediately.",
    ),
)
def test_no_time_policy_rejects_relative_chronological_and_duration_language(
    temporal_text: str,
) -> None:
    assert "DATE_FORBIDDEN" in validate_visible_text(temporal_text).error_codes


@pytest.mark.parametrize(
    "temporal_text",
    (
        "The review starts Monday.",
        "The review starts at 3 PM.",
        "The review starts at 08:30.",
        "The review lasts two hours.",
        "The review lasts 30 minutes.",
        "The review continues for a week.",
        "The review occurs every week.",
        "The design supports long-term monitoring.",
        "The system is stable at present.",
        "FY25 defines the target.",
        "The platform reflects 1990s constraints.",
        "The coming months expand validation.",
        "The review starts at noon.",
        "The review ends at midnight.",
        "The review starts at three o'clock.",
        "The review lasts one and a half hours.",
        "The review occurs twice per week.",
        "The review occurs each week.",
        "The review occurs per week.",
        "Fiscal year twenty-five defines the target.",
        "The method reflects twentieth century practice.",
        "The design will expand validation.",
        "The planned review remains bounded.",
        "The result was reviewed recently.",
        "The design supports short-term monitoring.",
        "The review occurs every other week.",
        "The review occurs on alternate weeks.",
        "The review occurs fortnightly.",
        "The review occurs biannually.",
    ),
)
def test_no_time_policy_rejects_additional_temporal_bypasses(
    temporal_text: str,
) -> None:
    assert "DATE_FORBIDDEN" in validate_visible_text(temporal_text).error_codes


def test_report_rejects_unallowed_fact_ids_and_quantities() -> None:
    report = _report().model_copy(
        update={
            "technical_solution": TechnicalSolutionSection(
                section_title="Technical Solution",
                paragraphs=("The unsupported result improves throughput by 73 percent.",),
                modules=("Validation Layer",),
                table=None,
                used_fact_ids=("fact-999",),
            )
        }
    )

    result = validate_report_ir(report, context=_context())

    assert {"FACT_ID_NOT_ALLOWED", "QUANTIFICATION_NOT_ALLOWED"} <= set(
        result.error_codes
    )


def _technical_facts_with_prohibited() -> TechnicalFacts:
    return TechnicalFacts(
        facts=(),
        technical_terms=(),
        prohibited=ProhibitedPaperMetadata(
            paper_title="Adaptive Validation Framework",
            authors=("Ada Smith",),
            affiliations=("Eastlake Research Institute",),
            organizations=("Eastlake Research Institute",),
            doi="10.1000/XYZ.1",
            publication_details=("Control Systems Conference",),
            dates=("June 2025",),
            references_citations=("Smith et al. [4]",),
            patents_ip_identifiers=("US 123 Patent",),
            formulas_equations=("E = mc^2",),
            figure_table_content_captions=("Figure 2: Validation Flow",),
        ),
    )


@pytest.mark.parametrize(
    "visible_fragment",
    (
        "adaptive-validation framework",
        "ADA SMITH",
        "eastlake research institute",
        "10.1000 xyz.1",
        "control systems conference",
        "smith et al 4",
        "us 123 patent",
        "e mc 2",
        "figure 2 validation flow",
    ),
)
def test_report_derives_normalized_prohibited_fragments_from_technical_facts(
    visible_fragment: str,
) -> None:
    report = _report().model_copy(
        update={
            "conclusion": _report().conclusion.model_copy(
                update={"paragraphs": (f"The report exposes {visible_fragment} here.",)}
            )
        }
    )
    context = _context().model_copy(
        update={"technical_facts": _technical_facts_with_prohibited()}
    )

    assert "PROHIBITED_SOURCE_CONTENT" in validate_report_ir(
        report, context=context
    ).error_codes


@pytest.mark.parametrize(
    ("artifact_text", "expected_code"),
    (
        ("The authors reported this result.", "SOURCE_ATTRIBUTION_FORBIDDEN"),
        ("This study established the method.", "SOURCE_ATTRIBUTION_FORBIDDEN"),
        ("Smith et al. described the method.", "CITATION_FORBIDDEN"),
        ("The work appeared at a validation conference.", "PUBLICATION_METADATA_FORBIDDEN"),
        ("The caption explains the validation flow.", "FIGURE_REFERENCE_FORBIDDEN"),
        ("Figure content shows the validation flow.", "FIGURE_REFERENCE_FORBIDDEN"),
        ("The formula expresses the relationship.", "FORMULA_FORBIDDEN"),
    ),
)
def test_visible_text_rejects_strengthened_source_artifact_categories(
    artifact_text: str,
    expected_code: str,
) -> None:
    assert expected_code in validate_visible_text(artifact_text).error_codes


@pytest.mark.parametrize(
    ("artifact_text", "expected_code"),
    (
        ("According to a study, the method remains bounded.", "SOURCE_ATTRIBUTION_FORBIDDEN"),
        ("Prior research describes the method.", "SOURCE_ATTRIBUTION_FORBIDDEN"),
        ("The manuscript describes the method.", "PUBLICATION_METADATA_FORBIDDEN"),
        ("The preprint describes the method.", "PUBLICATION_METADATA_FORBIDDEN"),
        ("The thesis describes the method.", "PUBLICATION_METADATA_FORBIDDEN"),
        ("Published in Nature, the method remains bounded.", "PUBLICATION_METADATA_FORBIDDEN"),
        ("Volume 12 Issue 3 describes the method.", "PUBLICATION_METADATA_FORBIDDEN"),
        ("Volume 12, Issue 3 describes the method.", "PUBLICATION_METADATA_FORBIDDEN"),
        ("E=mc² expresses the relationship.", "FORMULA_FORBIDDEN"),
        ("According to research, the method remains bounded.", "SOURCE_ATTRIBUTION_FORBIDDEN"),
        ("A paper describes the method.", "SOURCE_ATTRIBUTION_FORBIDDEN"),
        ("Our study describes the method.", "SOURCE_ATTRIBUTION_FORBIDDEN"),
        ("Scholars reported the method.", "SOURCE_ATTRIBUTION_FORBIDDEN"),
        ("The dissertation describes the method.", "PUBLICATION_METADATA_FORBIDDEN"),
        ("The abstract describes the method.", "PUBLICATION_METADATA_FORBIDDEN"),
        ("Vol. 12 No. 3 describes the method.", "PUBLICATION_METADATA_FORBIDDEN"),
        ("F=ma expresses the relationship.", "FORMULA_FORBIDDEN"),
        ("y=mx+b expresses the relationship.", "FORMULA_FORBIDDEN"),
    ),
)
def test_visible_text_rejects_additional_source_artifact_bypasses(
    artifact_text: str,
    expected_code: str,
) -> None:
    assert expected_code in validate_visible_text(artifact_text).error_codes


@pytest.mark.parametrize(
    "artifact_text",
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
def test_visible_text_rejects_extended_source_reporting_verbs(
    artifact_text: str,
) -> None:
    assert "SOURCE_ATTRIBUTION_FORBIDDEN" in validate_visible_text(
        artifact_text
    ).error_codes


@pytest.mark.parametrize(
    "artifact_text",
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
def test_visible_text_rejects_auxiliary_source_attribution(
    artifact_text: str,
) -> None:
    assert "SOURCE_ATTRIBUTION_FORBIDDEN" in validate_visible_text(
        artifact_text
    ).error_codes


@pytest.mark.parametrize(
    "artifact_text",
    (
        "The studies have demonstrated the method.",
        "The papers have shown the method.",
        "The study may have been being evaluated.",
        "The study has clearly demonstrated the method.",
        "The research does indicate the method.",
        "The paper did not demonstrate the method.",
    ),
)
def test_visible_text_rejects_token_walked_source_attribution(
    artifact_text: str,
) -> None:
    assert "SOURCE_ATTRIBUTION_FORBIDDEN" in validate_visible_text(
        artifact_text
    ).error_codes


@pytest.mark.parametrize(
    "artifact_text",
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
def test_visible_text_expands_audited_source_bridge_contractions(
    artifact_text: str,
) -> None:
    assert "SOURCE_ATTRIBUTION_FORBIDDEN" in validate_visible_text(
        artifact_text
    ).error_codes


@pytest.mark.parametrize("apostrophe", ("'", "’"))
@pytest.mark.parametrize(
    ("contraction", "reporting_verb"),
    (
        ("hasn't", "demonstrated"),
        ("haven't", "demonstrated"),
        ("hadn't", "demonstrated"),
        ("isn't", "demonstrating"),
        ("aren't", "demonstrating"),
        ("wasn't", "evaluated"),
        ("weren't", "evaluated"),
        ("doesn't", "indicate"),
        ("don't", "demonstrate"),
        ("didn't", "demonstrate"),
        ("can't", "demonstrate"),
        ("couldn't", "demonstrate"),
        ("won't", "indicate"),
        ("wouldn't", "indicate"),
        ("shouldn't", "indicate"),
        ("mustn't", "indicate"),
        ("mightn't", "indicate"),
    ),
)
def test_visible_text_expands_every_audited_negative_bridge_contraction(
    contraction: str,
    reporting_verb: str,
    apostrophe: str,
) -> None:
    surface = contraction.replace("'", apostrophe)
    artifact_text = f"The study {surface} {reporting_verb} the method."

    assert "SOURCE_ATTRIBUTION_FORBIDDEN" in validate_visible_text(
        artifact_text
    ).error_codes


@pytest.mark.parametrize(
    "artifact_text",
    (
        "The study shan't demonstrate the method.",
        "The study shan’t demonstrate the method.",
        "The study mayn't demonstrate the method.",
        "The study mayn’t demonstrate the method.",
    ),
)
def test_visible_text_expands_remaining_standard_negative_bridge_contractions(
    artifact_text: str,
) -> None:
    assert "SOURCE_ATTRIBUTION_FORBIDDEN" in validate_visible_text(
        artifact_text
    ).error_codes


def test_negative_contraction_table_closes_the_source_bridge_vocabulary() -> None:
    mapped_bridge_words = {
        expansion[0]
        for expansion in report_validate._SOURCE_BRIDGE_CONTRACTIONS.values()
    }

    assert all(
        expansion[1] == "not"
        for expansion in report_validate._SOURCE_BRIDGE_CONTRACTIONS.values()
    )
    assert (
        mapped_bridge_words
        | report_validate._SOURCE_BRIDGE_NO_STANDARD_NEGATIVE_CONTRACTION
    ) == report_validate._SOURCE_BRIDGE_WORDS


def test_report_rejects_prohibited_author_surname_only() -> None:
    report = _report().model_copy(
        update={
            "conclusion": _report().conclusion.model_copy(
                update={"paragraphs": ("Doe describes the bounded method.",)}
            )
        }
    )
    technical_facts = _technical_facts_with_prohibited().model_copy(
        update={
            "prohibited": _technical_facts_with_prohibited().prohibited.model_copy(
                update={"authors": ("Ada Doe",)}
            )
        }
    )

    assert "PROHIBITED_SOURCE_CONTENT" in validate_report_ir(
        report,
        context=_context().model_copy(update={"technical_facts": technical_facts}),
    ).error_codes


@pytest.mark.parametrize(
    ("author", "ordinary_text"),
    (
        ("Ada Green", "A green indicator confirms the boundary."),
        ("Ada May", "The May controller validates permission."),
    ),
)
def test_author_surname_detection_requires_citation_context(
    author: str,
    ordinary_text: str,
) -> None:
    report = _report().model_copy(
        update={
            "conclusion": _report().conclusion.model_copy(
                update={"paragraphs": (ordinary_text,)}
            )
        }
    )
    technical_facts = _technical_facts_with_prohibited().model_copy(
        update={
            "prohibited": _technical_facts_with_prohibited().prohibited.model_copy(
                update={"authors": (author,)}
            )
        }
    )

    assert "PROHIBITED_SOURCE_CONTENT" not in validate_report_ir(
        report,
        context=_context().model_copy(update={"technical_facts": technical_facts}),
    ).error_codes


@pytest.mark.parametrize(
    "author_reference",
    (
        "Green explains the method.",
        "Green observes the boundary.",
        "Green notes the result.",
        "Green suggests the method.",
        "Green presents the evidence.",
        "Green shows the relationship.",
    ),
)
def test_author_surname_detection_uses_attribution_structure(
    author_reference: str,
) -> None:
    report = _report().model_copy(
        update={
            "conclusion": _report().conclusion.model_copy(
                update={"paragraphs": (author_reference,)}
            )
        }
    )
    technical_facts = _technical_facts_with_prohibited().model_copy(
        update={
            "prohibited": _technical_facts_with_prohibited().prohibited.model_copy(
                update={"authors": ("Ada Green",)}
            )
        }
    )

    assert "PROHIBITED_SOURCE_CONTENT" in validate_report_ir(
        report,
        context=_context().model_copy(update={"technical_facts": technical_facts}),
    ).error_codes


@pytest.mark.parametrize(
    "author_reference",
    (
        "Green wrote the method.",
        "Green found the result.",
        "Green said the method works.",
        "Green's study reports the result.",
        "Green and colleagues report the result.",
    ),
)
def test_author_surname_detection_covers_irregular_and_citation_structures(
    author_reference: str,
) -> None:
    report = _report().model_copy(
        update={
            "conclusion": _report().conclusion.model_copy(
                update={"paragraphs": (author_reference,)}
            )
        }
    )
    technical_facts = _technical_facts_with_prohibited().model_copy(
        update={
            "prohibited": _technical_facts_with_prohibited().prohibited.model_copy(
                update={"authors": ("Ada Green",)}
            )
        }
    )

    assert "PROHIBITED_SOURCE_CONTENT" in validate_report_ir(
        report,
        context=_context().model_copy(update={"technical_facts": technical_facts}),
    ).error_codes


@pytest.mark.parametrize(
    ("author", "ordinary_text"),
    (
        ("Ada Green", "Green fields support validation."),
        ("Ada May", "May flowers bloom freely."),
    ),
)
def test_author_surname_detection_allows_ordinary_title_case_phrases(
    author: str,
    ordinary_text: str,
) -> None:
    report = _report().model_copy(
        update={
            "conclusion": _report().conclusion.model_copy(
                update={"paragraphs": (ordinary_text,)}
            )
        }
    )
    technical_facts = _technical_facts_with_prohibited().model_copy(
        update={
            "prohibited": _technical_facts_with_prohibited().prohibited.model_copy(
                update={"authors": (author,)}
            )
        }
    )

    assert "PROHIBITED_SOURCE_CONTENT" not in validate_report_ir(
        report,
        context=_context().model_copy(update={"technical_facts": technical_facts}),
    ).error_codes


def test_visible_text_allows_abstract_technical_interface() -> None:
    assert "PUBLICATION_METADATA_FORBIDDEN" not in validate_visible_text(
        "The abstract interface isolates implementation details."
    ).error_codes


def test_visible_text_allows_abstract_technical_class() -> None:
    assert "PUBLICATION_METADATA_FORBIDDEN" not in validate_visible_text(
        "The abstract class supports extension."
    ).error_codes


def test_quantitative_allowlist_uses_exact_number_tokens_not_substrings() -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": ("The supported ratio is 20 percent.",)}
            )
        }
    )
    context = _context().model_copy(
        update={"allowed_quantitative_claims": ("120 percent",)}
    )

    assert "QUANTIFICATION_NOT_ALLOWED" in validate_report_ir(
        report, context=context
    ).error_codes


@pytest.mark.parametrize("unsupported_token", ("12x", "12ms"))
def test_quantitative_allowlist_preserves_attached_units_and_multipliers(
    unsupported_token: str,
) -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": (f"The measured value is {unsupported_token}.",)}
            )
        }
    )
    context = _context().model_copy(
        update={"allowed_quantitative_claims": ("The input uses 12 sensors.",)}
    )

    assert "QUANTIFICATION_NOT_ALLOWED" in validate_report_ir(
        report, context=context
    ).error_codes


def test_quantitative_allowlist_accepts_the_exact_number_and_unit_phrase() -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": ("The input uses 12 sensors.",)}
            )
        }
    )
    context = _context().model_copy(
        update={"allowed_quantitative_claims": ("The input uses 12 sensors.",)}
    )

    assert "QUANTIFICATION_NOT_ALLOWED" not in validate_report_ir(
        report, context=context
    ).error_codes


@pytest.mark.parametrize(
    ("text", "expected_token"),
    (
        ("The latency is 1e3 ms.", "1e3 ms"),
        ("The area is 12m².", "12m²"),
        ("The value is 12kg·m/s².", "12kg·m/s²"),
        ("The multiplier is 12×3.", "12x3"),
        ("The width is ½ inch.", "1/2 inch"),
        ("The temperature is −12 °C.", "-12 °c"),
        ("The latency is .5 ms.", "0.5 ms"),
        ("The width is 1½ inch.", "1 1/2 inch"),
        ("The mass is 1,000,000 kg.", "1,000,000 kg"),
        ("The width is 1 1/2 inch.", "1 1/2 inch"),
        ("The mass is 1.000.000 kg.", "1.000.000 kg"),
    ),
)
def test_quantitative_tokens_preserve_complete_values_units_and_signs(
    text: str,
    expected_token: str,
) -> None:
    assert quantitative_tokens(text) == (expected_token,)


@pytest.mark.parametrize(
    ("text", "expected_token"),
    (
        ("The voltage is -.5 V.", "-0.5 v"),
        ("The voltage is -½ V.", "-1/2 v"),
    ),
)
def test_quantitative_tokens_accept_ascii_sign_before_supported_fraction_starts(
    text: str,
    expected_token: str,
) -> None:
    assert quantitative_tokens(text) == (expected_token,)


@pytest.mark.parametrize(
    ("text", "expected_token"),
    (
        ("The budget is $12.", "$12"),
        ("The budget is €12.", "€12"),
        ("The leverage ratio is 3:1.", "3:1"),
        ("The supported range is 3–5 ms.", "3-5 ms"),
        ("The result improves by twelve percent.", "12 percent"),
        ("The batch contains a dozen.", "12"),
        ("The third option remains bounded.", "3rd"),
    ),
)
def test_quantitative_tokens_cover_currency_ratios_ranges_and_words(
    text: str,
    expected_token: str,
) -> None:
    assert quantitative_tokens(text) == (expected_token,)


@pytest.mark.parametrize(
    ("text", "expected_tokens"),
    (
        ("The mass is twelve kg.", ("12 kg",)),
        ("The batch contains a dozen sensors.", ("12 sensors",)),
        ("The range is three to five ms.", ("3-5 ms",)),
        ("The length is twelve meters.", ("12 meters",)),
        ("The budget is USD 12.", ("usd 12",)),
        ("The budget is ₹12.", ("₹12",)),
        ("The result improves by half a percent.", ("0.5 percent",)),
        ("The method doubles throughput.", ("2x",)),
        ("The design uses first-class validation.", ()),
    ),
)
def test_word_quantity_tokens_preserve_meaning_and_avoid_lexical_compounds(
    text: str,
    expected_tokens: tuple[str, ...],
) -> None:
    assert quantitative_tokens(text) == expected_tokens


@pytest.mark.parametrize(
    ("text", "expected_tokens"),
    (
        ("The output doubled.", ("2x",)),
        ("The output is doubling.", ("2x",)),
        ("The system runs twice.", ("2x",)),
        ("The gain is half percent.", ("0.5 percent",)),
        ("The batch contains twelve and thirteen sensors.", ("12", "13 sensors")),
        ("The batch contains one hundred and five sensors.", ("105 sensors",)),
    ),
)
def test_word_quantity_tokens_cover_inflections_and_distinct_cardinals(
    text: str,
    expected_tokens: tuple[str, ...],
) -> None:
    assert quantitative_tokens(text) == expected_tokens


@pytest.mark.parametrize(
    "idiomatic_text",
    (
        "The module doubles as a controller.",
        "Think twice before selecting the channel.",
    ),
)
def test_multiplier_idioms_do_not_create_quantitative_claims(
    idiomatic_text: str,
) -> None:
    assert quantitative_tokens(idiomatic_text) == ()


@pytest.mark.parametrize(
    "claim_text",
    (
        "The method doubles throughput.",
        "The measured output doubled.",
        "The output is doubling.",
        "The system runs twice.",
    ),
)
def test_multiplier_claims_remain_quantitative(claim_text: str) -> None:
    assert quantitative_tokens(claim_text) == ("2x",)


def test_distinct_word_cardinals_do_not_inherit_combined_quantity_authorization() -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={
                    "paragraphs": (
                        "The batch contains twelve and thirteen sensors.",
                    )
                }
            )
        }
    )
    context = _context().model_copy(
        update={"allowed_quantitative_claims": ("25 sensors",)}
    )

    assert "QUANTIFICATION_NOT_ALLOWED" in validate_report_ir(
        report, context=context
    ).error_codes


def test_distinct_word_cardinals_accept_exact_canonical_authorization() -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={
                    "paragraphs": (
                        "The batch contains twelve and thirteen sensors.",
                    )
                }
            )
        }
    )
    context = _context().model_copy(
        update={"allowed_quantitative_claims": ("12", "13 sensors")}
    )

    assert "QUANTIFICATION_NOT_ALLOWED" not in validate_report_ir(
        report, context=context
    ).error_codes


@pytest.mark.parametrize("currency_quantity", ("$12", "€12"))
def test_currency_prefixed_quantity_does_not_equal_bare_allowlist_number(
    currency_quantity: str,
) -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": (f"The unsupported budget is {currency_quantity}.",)}
            )
        }
    )
    context = _context().model_copy(update={"allowed_quantitative_claims": ("12",)})

    assert "QUANTIFICATION_NOT_ALLOWED" in validate_report_ir(
        report, context=context
    ).error_codes


def test_word_number_quantity_matches_canonical_numeric_allowlist() -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": ("The result improves by twelve percent.",)}
            )
        }
    )
    context = _context().model_copy(
        update={"allowed_quantitative_claims": ("12 percent",)}
    )

    assert "QUANTIFICATION_NOT_ALLOWED" not in validate_report_ir(
        report, context=context
    ).error_codes


def test_a_dozen_is_scanned_and_requires_allowlist_support() -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": ("The unsupported batch contains a dozen.",)}
            )
        }
    )

    assert "QUANTIFICATION_NOT_ALLOWED" in validate_report_ir(
        report, context=_context()
    ).error_codes


@pytest.mark.parametrize(
    "unsupported_quantity",
    ("twelve kg", "a dozen sensors", "USD 12", "₹12", "half a percent", "doubles"),
)
def test_word_quantity_units_do_not_inherit_bare_number_authorization(
    unsupported_quantity: str,
) -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={"paragraphs": (f"The unsupported value is {unsupported_quantity}.",)}
            )
        }
    )
    context = _context().model_copy(update={"allowed_quantitative_claims": ("12",)})

    assert "QUANTIFICATION_NOT_ALLOWED" in validate_report_ir(
        report, context=context
    ).error_codes


@pytest.mark.parametrize(
    "unsupported_quantity",
    (
        "1e3 ms",
        "12m²",
        "12kg·m/s²",
        "12×3",
        "½ inch",
        "−12 °C",
        ".5 ms",
        "1½ inch",
        "1,000,000 kg",
        "1 1/2 inch",
        "1.000.000 kg",
    ),
)
def test_complete_unsupported_quantities_cannot_evade_report_validation(
    unsupported_quantity: str,
) -> None:
    report = _report().model_copy(
        update={
            "technical_solution": _report().technical_solution.model_copy(
                update={
                    "paragraphs": (f"The unsupported value is {unsupported_quantity}.",)
                }
            )
        }
    )

    assert "QUANTIFICATION_NOT_ALLOWED" in validate_report_ir(
        report, context=_context()
    ).error_codes


def test_validation_error_codes_are_stable_and_deduplicated() -> None:
    result = validate_visible_text("June 2025 and June 2025. 项目。项目。")

    assert result.error_codes == ("CHINESE_FORBIDDEN", "DATE_FORBIDDEN")


def test_goal_presentation_table_does_not_conflict_with_background_narrative_mode(
    sample_table: StructuredTable,
) -> None:
    goal_strategy = _strategy(
        strategy_id="goal_presentation.02",
        table_mode="required",
        table_count=1,
    )
    context = _context().model_copy(
        update={
            "strategies": _context().strategies.model_copy(
                update={"goal_presentation": goal_strategy}
            )
        }
    )
    report = _report().model_copy(
        update={
            "background_goals": _report().background_goals.model_copy(
                update={"table": sample_table}
            )
        }
    )

    result = validate_report_ir(report, context=context)
    background_issues = {
        issue.code for issue in result.issues if issue.section_id == "background_goals"
    }

    assert "TABLE_FORBIDDEN" not in background_issues
    assert "TABLE_REQUIRED" not in background_issues
