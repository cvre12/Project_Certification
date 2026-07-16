from pathlib import Path

import pytest
from pydantic import ValidationError

from project_report.business.context import BusinessContext
from project_report.errors import TeamPositionError
from project_report.models.input import ReportRequest
from project_report.names.models import NameCandidate
from project_report.team.build import TeamBuildInput, build_team, validate_position


def _request(team_position: int = 2, name: str = "Iris Vale") -> ReportRequest:
    return ReportRequest(
        name=name,
        organization="  Northbridge Systems, Inc.  ",
        position="Research Lead",
        work_content="Applied research and system validation.",
        team_position=team_position,
        total_words=8000,
        pdf_path=Path("paper.pdf"),
    )


@pytest.fixture()
def academic_team_input() -> TeamBuildInput:
    return TeamBuildInput(
        request=_request(),
        business_context=BusinessContext(
            organization="  Northbridge Systems, Inc.  ",
            organization_kind="academic",
            domain="Applied energy systems research",
            role_required=False,
        ),
        team_size=5,
        candidates=(
            NameCandidate(first_name="Elian", last_name="Voss"),
            NameCandidate(first_name="Mira", last_name="Stone"),
            NameCandidate(first_name="Nolan", last_name="Reed"),
            NameCandidate(first_name="Priya", last_name="Hart"),
        ),
    )


def test_academic_team_has_no_roles(academic_team_input: TeamBuildInput) -> None:
    team = build_team(academic_team_input)

    assert team.role_required is False
    assert all(member.role is None for member in team.members)
    assert all(member.responsibilities for member in team.members)


def test_corporate_team_uses_roles_and_preserves_organization_verbatim() -> None:
    request = _request()
    team = build_team(
        TeamBuildInput(
            request=request,
            business_context=BusinessContext(
                organization=request.organization,
                organization_kind="corporate",
                domain="Industrial software delivery",
                role_required=True,
            ),
            team_size=5,
            candidates=(
                NameCandidate(first_name="Elian", last_name="Voss"),
                NameCandidate(first_name="Mira", last_name="Stone"),
                NameCandidate(first_name="Nolan", last_name="Reed"),
                NameCandidate(first_name="Priya", last_name="Hart"),
            ),
        )
    )

    assert team.organization == request.organization
    assert team.role_required is True
    assert all(member.role for member in team.members)
    assert all(member.responsibilities for member in team.members)
    assert team.members[request.team_position - 1].full_name == request.name
    assert team.members[request.team_position - 1].role == request.position
    assert team.members[request.team_position - 1].responsibilities


def test_team_composition_prompt_requires_responsibility_table_shapes() -> None:
    prompt = Path("assets/prompts/tasks/team-composition.md").read_text(
        encoding="utf-8"
    )

    assert "Name | Responsibilities" in prompt
    assert "Name | Role | Responsibilities" in prompt
    assert "`role_required`" in prompt
    assert "not report text" in prompt


def test_team_position_exceeding_frozen_size_raises_project_error() -> None:
    with pytest.raises(
        TeamPositionError,
        match="requested position 4 exceeds frozen team size 3",
    ):
        validate_position(team_size=3, requested_position=4)


@pytest.mark.parametrize("team_size", [3, 10])
def test_team_build_input_rejects_impossible_frozen_team_sizes(
    team_size: int,
) -> None:
    with pytest.raises(ValidationError, match="team_size"):
        TeamBuildInput(
            request=_request(),
            business_context=BusinessContext(
                organization="  Northbridge Systems, Inc.  ",
                organization_kind="academic",
                domain="Applied energy systems research",
                role_required=False,
            ),
            team_size=team_size,
            candidates=(
                NameCandidate(first_name="Elian", last_name="Voss"),
                NameCandidate(first_name="Mira", last_name="Stone"),
                NameCandidate(first_name="Nolan", last_name="Reed"),
                NameCandidate(first_name="Priya", last_name="Hart"),
            ),
        )


def test_build_team_accepts_user_name_that_is_forbidden_only_for_candidates() -> None:
    request = _request(name="John Smith")

    team = build_team(
        TeamBuildInput(
            request=request,
            business_context=BusinessContext(
                organization=request.organization,
                organization_kind="academic",
                domain="Applied energy systems research",
                role_required=False,
            ),
            team_size=5,
            candidates=(
                NameCandidate(first_name="Elian", last_name="Voss"),
                NameCandidate(first_name="Mira", last_name="Stone"),
                NameCandidate(first_name="Nolan", last_name="Reed"),
                NameCandidate(first_name="Priya", last_name="Hart"),
            ),
        )
    )

    assert team.members[request.team_position - 1].full_name == "John Smith"


def test_build_team_accepts_multi_token_user_name_without_candidate_parsing() -> None:
    request = _request(name="John Quincy Smith")

    team = build_team(
        TeamBuildInput(
            request=request,
            business_context=BusinessContext(
                organization=request.organization,
                organization_kind="academic",
                domain="Applied energy systems research",
                role_required=False,
            ),
            team_size=5,
            candidates=(
                NameCandidate(first_name="Elian", last_name="Voss"),
                NameCandidate(first_name="Mira", last_name="Stone"),
                NameCandidate(first_name="Nolan", last_name="Reed"),
                NameCandidate(first_name="Priya", last_name="Hart"),
            ),
        )
    )

    assert team.members[request.team_position - 1].full_name == "John Quincy Smith"


def test_build_team_rejects_generated_candidate_matching_user_name() -> None:
    request = _request(name="Iris Vale")

    with pytest.raises(ValueError, match="current team"):
        build_team(
            TeamBuildInput(
                request=request,
                business_context=BusinessContext(
                    organization=request.organization,
                    organization_kind="academic",
                    domain="Applied energy systems research",
                    role_required=False,
                ),
                team_size=5,
                candidates=(
                    NameCandidate(first_name="Elian", last_name="Voss"),
                    NameCandidate(first_name="Iris", last_name="Stone"),
                    NameCandidate(first_name="Nolan", last_name="Reed"),
                    NameCandidate(first_name="Priya", last_name="Hart"),
                ),
            )
        )


def test_build_team_rejects_canonically_equivalent_user_first_name() -> None:
    request = _request(name="Jos\u00e9 Vale")

    with pytest.raises(ValueError, match="current team first name"):
        build_team(
            TeamBuildInput(
                request=request,
                business_context=BusinessContext(
                    organization=request.organization,
                    organization_kind="academic",
                    domain="Applied energy systems research",
                    role_required=False,
                ),
                team_size=5,
                candidates=(
                    NameCandidate(first_name="Jose\u0301", last_name="Voss"),
                    NameCandidate(first_name="Mira", last_name="Stone"),
                    NameCandidate(first_name="Nolan", last_name="Reed"),
                    NameCandidate(first_name="Priya", last_name="Hart"),
                ),
            )
        )


def test_build_team_rejects_canonically_equivalent_user_last_name() -> None:
    request = _request(name="Iris Garc\u00eda")

    with pytest.raises(ValueError, match="current team last name"):
        build_team(
            TeamBuildInput(
                request=request,
                business_context=BusinessContext(
                    organization=request.organization,
                    organization_kind="academic",
                    domain="Applied energy systems research",
                    role_required=False,
                ),
                team_size=5,
                candidates=(
                    NameCandidate(first_name="Elian", last_name="Garci\u0301a"),
                    NameCandidate(first_name="Mira", last_name="Stone"),
                    NameCandidate(first_name="Nolan", last_name="Reed"),
                    NameCandidate(first_name="Priya", last_name="Hart"),
                ),
            )
        )


def test_team_builder_rejects_too_few_valid_name_candidates(
    academic_team_input: TeamBuildInput,
) -> None:
    with pytest.raises(ValueError, match="team size"):
        build_team(
            academic_team_input.model_copy(
                update={"candidates": (NameCandidate(first_name="Elian", last_name="Voss"),)}
            )
        )
