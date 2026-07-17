from pathlib import Path

import pytest

from project_report.business.context import (
    BusinessContext,
    BusinessContextError,
    build_business_context_prompt,
    parse_business_context_response,
)
from project_report.models.input import ReportRequest


def _request(
    *,
    organization: str = "Massachusetts Institute of Technology",
    position: str = "Research Assistant",
) -> ReportRequest:
    return ReportRequest(
        name="Avery Stone",
        organization=organization,
        position=position,
        work_content="Built and validated technical prototypes.",
        team_position=1,
        total_words=8000,
        pdf_path=Path("paper.pdf"),
    )


def test_mit_response_is_academic_and_preserves_input_fields_verbatim() -> None:
    request = _request()

    context = parse_business_context_response(
        """
        {
          "organization": "Massachusetts Institute of Technology",
          "organization_kind": "academic",
          "domain": "technical research and education",
          "job_position": "Research Assistant",
          "business_context": "Technical research support.",
          "role_required": false
        }
        """,
        request,
    )

    assert context == BusinessContext(
        organization="Massachusetts Institute of Technology",
        organization_kind="academic",
        domain="technical research and education",
        job_position="Research Assistant",
        business_context="Technical research support.",
        role_required=False,
    )


def test_corporate_response_requires_role_flag_true() -> None:
    request = _request(
        organization="Northbridge Systems, Inc.",
        position="Validation Lead",
    )

    context = parse_business_context_response(
        """
        {
          "organization": "Northbridge Systems, Inc.",
          "organization_kind": "corporate",
          "domain": "technical systems validation",
          "job_position": "Validation Lead",
          "business_context": "Technical validation leadership.",
          "role_required": true
        }
        """,
        request,
    )

    assert context.role_required is True
    assert context.organization == request.organization
    assert context.job_position == request.position


def test_rejects_changed_organization_or_position() -> None:
    request = _request(
        organization="  Northbridge Systems, Inc.  ",
        position="Validation Lead",
    )

    with pytest.raises(BusinessContextError, match="organization"):
        parse_business_context_response(
            """
            {
              "organization": "Northbridge Systems, Inc.",
              "organization_kind": "corporate",
              "domain": "technical systems validation",
              "job_position": "Validation Lead",
              "business_context": "Technical validation leadership.",
              "role_required": true
            }
            """,
            request,
        )

    with pytest.raises(BusinessContextError, match="job_position"):
        parse_business_context_response(
            """
            {
              "organization": "  Northbridge Systems, Inc.  ",
              "organization_kind": "corporate",
              "domain": "technical systems validation",
              "job_position": "Senior Validation Lead",
              "business_context": "Technical validation leadership.",
              "role_required": true
            }
            """,
            request,
        )


def test_rejects_non_strict_json_shape_and_role_flag_leakage() -> None:
    request = _request()

    with pytest.raises(BusinessContextError, match="strict JSON"):
        parse_business_context_response(
            """
            {
              "organization": "Massachusetts Institute of Technology",
              "organization_kind": "academic",
              "domain": "technical research and education",
              "job_position": "Research Assistant",
              "business_context": "Technical research support.",
              "role_required": false,
              "confidence": 0.9
            }
            """,
            request,
        )

    with pytest.raises(BusinessContextError, match="role_required"):
        parse_business_context_response(
            """
            {
              "organization": "Massachusetts Institute of Technology",
              "organization_kind": "academic",
              "domain": "technical research and education",
              "job_position": "Research Assistant",
              "business_context": "The role_required flag is false.",
              "role_required": false
            }
            """,
            request,
        )


def test_prompt_is_xml_strict_json_and_blocks_world_knowledge_guessing() -> None:
    request = _request()
    prompt = build_business_context_prompt(request)
    prompt_file = Path("assets/prompts/tasks/business-context.xml").read_text(
        encoding="utf-8"
    )
    combined = f"{prompt.system}\n{prompt.user}\n{prompt_file}"

    assert "<business_context_task>" in prompt.system
    assert "<output_contract>" in prompt.system
    assert "strict JSON" in prompt.system
    assert request.organization in prompt.user
    assert request.position in prompt.user
    assert "Massachusetts Institute of Technology" in prompt.system
    assert "best possible guess" not in combined
    assert "Known companies" not in combined
    assert "unrestricted world-knowledge" not in combined
