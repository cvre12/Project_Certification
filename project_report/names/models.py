from pydantic import BaseModel, ConfigDict, computed_field, field_validator


class NameCandidate(BaseModel):
    """A fictional English first/last name candidate."""

    model_config = ConfigDict(frozen=True)

    first_name: str
    last_name: str

    @field_validator("first_name", "last_name")
    @classmethod
    def validate_part(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("name parts are required")
        if any(character.isspace() for character in value.strip()):
            raise ValueError("name parts must not contain whitespace")
        return value.strip()

    @computed_field
    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


class NameReservation(BaseModel):
    """A repository row for a reserved or committed fictional name."""

    model_config = ConfigDict(frozen=True)

    normalized_full_name: str
    first_name: str
    last_name: str
    task_id: str
    status: str
