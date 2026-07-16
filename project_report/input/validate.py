from pathlib import Path
import unicodedata

from project_report.errors import InputValidationError
from project_report.models.input import ReportRequest


def _validate_required_text(field_name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise InputValidationError(f"{field_name} is required")


def _validate_english_identity(field_name: str, value: str) -> None:
    _validate_required_text(field_name, value)
    preceding_latin_base = False
    for character in value:
        category = unicodedata.category(character)
        if category.startswith("L"):
            if "LATIN" not in unicodedata.name(character, ""):
                raise InputValidationError(f"{field_name} must be English")
            preceding_latin_base = True
        elif category.startswith("M"):
            if not preceding_latin_base:
                raise InputValidationError(f"{field_name} must be English")
        else:
            preceding_latin_base = False
            if category.startswith("C"):
                raise InputValidationError(f"{field_name} must be English")


def _validate_positive_integer(field_name: str, value: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise InputValidationError(f"{field_name} must be a positive integer")


def validate_request(
    name: str,
    organization: str,
    position: str,
    work_content: str,
    team_position: int,
    total_words: int,
    pdf_paths: list[Path],
) -> ReportRequest:
    """Validate the complete user-controlled input surface for one run."""

    _validate_english_identity("name", name)
    _validate_english_identity("organization", organization)
    _validate_english_identity("position", position)
    _validate_required_text("work_content", work_content)
    _validate_positive_integer("team_position", team_position)
    _validate_positive_integer("total_words", total_words)

    if len(pdf_paths) != 1:
        raise InputValidationError("exactly one PDF is required")
    pdf_path = Path(pdf_paths[0])
    if pdf_path.suffix.lower() != ".pdf":
        raise InputValidationError("paper path must use the .pdf extension")
    if not pdf_path.is_file():
        raise InputValidationError(f"PDF does not exist: {pdf_path}")

    return ReportRequest(
        name=name,
        organization=organization,
        position=position,
        work_content=work_content,
        team_position=team_position,
        total_words=total_words,
        pdf_path=pdf_path,
        output_language="English",
    )


__all__ = ["InputValidationError", "validate_request"]
