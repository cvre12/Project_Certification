from pydantic import BaseModel, ConfigDict, Field, model_validator

from project_report.business.context import BusinessContext
from project_report.errors import TeamPositionError
from project_report.models.input import ReportRequest
from project_report.names.models import NameCandidate
from project_report.names.normalize import normalize_full_name, normalize_name_part
from project_report.names.similarity import (
    DEFAULT_SIMILARITY_THRESHOLD,
    assert_name_candidates_allowed,
    similarity_ratio,
)


class TeamMember(BaseModel):
    """One member of the generated team composition."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    full_name: str
    organization: str
    responsibilities: str
    role: str | None = None


class TeamComposition(BaseModel):
    """Validated team structure for the report."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization: str
    role_required: bool
    members: tuple[TeamMember, ...]


class TeamBuildInput(BaseModel):
    """Inputs needed to build a team after team size has been frozen."""

    model_config = ConfigDict(frozen=True)

    request: ReportRequest
    business_context: BusinessContext
    team_size: int = Field(ge=5, le=9)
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
            responsibilities=_responsibilities_for_index(index),
            role=_role_for_index(index) if input.business_context.role_required else None,
        )
        for index, candidate in enumerate(selected_candidates, start=1)
    ]
    requested_member = TeamMember(
        full_name=input.request.name,
        organization=input.request.organization,
        responsibilities=input.request.work_content,
        role=input.request.position if input.business_context.role_required else None,
    )
    insertion_index = input.request.team_position - 1
    members = (
        generated_members[:insertion_index]
        + [requested_member]
        + generated_members[insertion_index:]
    )

    assert_name_candidates_allowed(selected_candidates)
    _assert_candidates_do_not_conflict_with_user_name(
        selected_candidates,
        input.request.name,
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


def _responsibilities_for_index(index: int) -> str:
    responsibilities = (
        "Coordinate project milestones and maintain delivery alignment.",
        "Analyze source material and translate findings into report inputs.",
        "Support implementation planning and document technical decisions.",
        "Validate outputs against project requirements and quality criteria.",
        "Manage operational details and cross-functional communication.",
        "Review deliverables for consistency, accuracy, and completeness.",
        "Maintain documentation structure and evidence traceability.",
        "Coordinate stakeholder feedback and final response preparation.",
    )
    return responsibilities[(index - 1) % len(responsibilities)]


def _assert_candidates_do_not_conflict_with_user_name(
    candidates: tuple[NameCandidate, ...],
    user_name: str,
    *,
    similarity_threshold: int = DEFAULT_SIMILARITY_THRESHOLD,
) -> None:
    user_first, user_last, user_full = _user_name_identity(user_name)

    for candidate in candidates:
        candidate_first = normalize_name_part(candidate.first_name)
        candidate_last = normalize_name_part(candidate.last_name)
        candidate_full = normalize_full_name(candidate.full_name)

        if candidate_full == user_full:
            raise ValueError(
                f"generated candidate conflicts with current team name: {candidate.full_name}"
            )
        if candidate_first == user_first:
            raise ValueError(
                f"generated candidate conflicts with current team first name: {candidate.first_name}"
            )
        if candidate_last == user_last:
            raise ValueError(
                f"generated candidate conflicts with current team last name: {candidate.last_name}"
            )

        ratios = (
            similarity_ratio(candidate_full, user_full),
            similarity_ratio(candidate_first, user_first),
            similarity_ratio(candidate_last, user_last),
        )
        if max(ratios) >= similarity_threshold:
            raise ValueError(
                f"generated candidate is highly similar to current team name: {candidate.full_name}"
            )


def _user_name_identity(user_name: str) -> tuple[str, str, str]:
    parts = user_name.strip().split()
    if not parts:
        raise ValueError("user name is required")
    return (
        normalize_name_part(parts[0]),
        normalize_name_part(parts[-1]),
        normalize_full_name(user_name),
    )
