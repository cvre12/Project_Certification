from pydantic import BaseModel, ConfigDict, PositiveInt, model_validator

from project_report.business.context import BusinessContext
from project_report.errors import TeamPositionError
from project_report.models.input import ReportRequest
from project_report.names.models import NameCandidate
from project_report.names.similarity import assert_name_candidates_allowed


class TeamMember(BaseModel):
    """One member of the generated team composition."""

    model_config = ConfigDict(frozen=True)

    full_name: str
    organization: str
    role: str | None = None


class TeamComposition(BaseModel):
    """Validated team structure for the report."""

    model_config = ConfigDict(frozen=True)

    organization: str
    role_required: bool
    members: tuple[TeamMember, ...]


class TeamBuildInput(BaseModel):
    """Inputs needed to build a team after team size has been frozen."""

    model_config = ConfigDict(frozen=True)

    request: ReportRequest
    business_context: BusinessContext
    team_size: PositiveInt
    candidates: tuple[NameCandidate, ...]

    @model_validator(mode="after")
    def validate_context_matches_request(self) -> "TeamBuildInput":
        if self.business_context.organization != self.request.organization:
            raise ValueError("business context organization must match request verbatim")
        return self


def validate_position(team_size: int, requested_position: int) -> None:
    if requested_position < 1:
        raise TeamPositionError("position must be positive")
    if requested_position > team_size:
        raise TeamPositionError(
            f"requested position {requested_position} exceeds frozen team size {team_size}"
        )


def build_team(input: TeamBuildInput) -> TeamComposition:
    validate_position(input.team_size, input.request.team_position)
    needed_candidates = input.team_size - 1
    if len(input.candidates) < needed_candidates:
        raise ValueError("not enough valid name candidates for team size")

    selected_candidates = input.candidates[:needed_candidates]
    generated_members = [
        TeamMember(
            full_name=candidate.full_name,
            organization=input.request.organization,
            role=_role_for_index(index) if input.business_context.role_required else None,
        )
        for index, candidate in enumerate(selected_candidates, start=1)
    ]
    requested_member = TeamMember(
        full_name=input.request.name,
        organization=input.request.organization,
        role=input.request.position if input.business_context.role_required else None,
    )
    insertion_index = input.request.team_position - 1
    members = (
        generated_members[:insertion_index]
        + [requested_member]
        + generated_members[insertion_index:]
    )

    assert_name_candidates_allowed(
        [
            _candidate_from_full_name(member.full_name)
            for member in members
        ]
    )
    return TeamComposition(
        organization=input.request.organization,
        role_required=input.business_context.role_required,
        members=tuple(members),
    )


def _role_for_index(index: int) -> str:
    roles = (
        "Project Coordinator",
        "Technical Analyst",
        "Implementation Specialist",
        "Validation Lead",
        "Operations Liaison",
        "Quality Reviewer",
        "Documentation Lead",
        "Stakeholder Liaison",
    )
    return roles[(index - 1) % len(roles)]


def _candidate_from_full_name(full_name: str) -> NameCandidate:
    first_name, last_name = full_name.split(" ", 1)
    return NameCandidate(first_name=first_name, last_name=last_name)
