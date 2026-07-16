from pathlib import Path

import pytest
from pydantic import ValidationError

from project_report.input.validate import InputValidationError, validate_request
from project_report.models.input import ReportRequest
from project_report.word_budget.allocate import WEIGHTS, allocate_word_budget


def _write_pdf(path: Path) -> Path:
    path.write_bytes(b"%PDF-1.7\n%%EOF\n")
    return path


def test_budget_sums_exactly_to_requested_total() -> None:
    budget = allocate_word_budget(8000)

    assert budget.total == 8000
    assert budget.executive_summary == 800
    assert budget.background_goals == 2400
    assert budget.team == 640
    assert budget.technical_solution == 2160
    assert budget.outcomes == 1360
    assert budget.conclusion == 640
    assert sum(budget.section_counts.values()) == 8000


@pytest.mark.parametrize("total", range(1, 301))
def test_budget_uses_largest_remainder_for_every_positive_total(total: int) -> None:
    budget = allocate_word_budget(total)
    counts = budget.section_counts

    assert sum(counts.values()) == total
    floors = {name: total * weight // 100 for name, weight in WEIGHTS.items()}
    remaining = total - sum(floors.values())
    ranked = sorted(
        WEIGHTS,
        key=lambda name: ((total * WEIGHTS[name]) % 100, name),
        reverse=True,
    )
    expected = floors | {
        name: floors[name] + (name in ranked[:remaining]) for name in WEIGHTS
    }
    assert counts == expected


@pytest.mark.parametrize("total", [0, -1])
def test_budget_rejects_non_positive_total(total: int) -> None:
    with pytest.raises(ValueError, match="positive"):
        allocate_word_budget(total)


def test_rejects_multiple_pdfs(tmp_path: Path) -> None:
    with pytest.raises(InputValidationError, match="exactly one PDF"):
        validate_request(
            name="Iris Vale",
            organization="Northbridge Systems",
            position="Research Lead",
            work_content="Leads applied research and system validation.",
            team_position=1,
            total_words=8000,
            pdf_paths=[tmp_path / "a.pdf", tmp_path / "b.pdf"],
        )


@pytest.mark.parametrize("pdf_paths", [[], [Path("paper.txt")]])
def test_rejects_missing_or_non_pdf_input(pdf_paths: list[Path]) -> None:
    with pytest.raises(InputValidationError, match=r"exactly one PDF|\.pdf"):
        validate_request(
            name="Iris Vale",
            organization="Northbridge Systems",
            position="Research Lead",
            work_content="Leads applied research and system validation.",
            team_position=1,
            total_words=8000,
            pdf_paths=pdf_paths,
        )


def test_rejects_pdf_path_that_is_not_a_file(tmp_path: Path) -> None:
    with pytest.raises(InputValidationError, match="does not exist"):
        validate_request(
            name="Iris Vale",
            organization="Northbridge Systems",
            position="Research Lead",
            work_content="Leads applied research and system validation.",
            team_position=1,
            total_words=8000,
            pdf_paths=[tmp_path / "missing.pdf"],
        )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", "艾瑞斯"),
        ("organization", "北桥系统"),
        ("position", "研究主管"),
        ("name", "アイリス"),
        ("organization", "노스브리지 시스템즈"),
        ("position", "Руководитель исследований"),
        ("name", "إيريس"),
        ("name", "\U00030000"),
        ("position", "Research\nLead"),
        ("name", "   "),
    ],
)
def test_rejects_non_english_or_blank_identity_fields(
    tmp_path: Path,
    field: str,
    value: str,
) -> None:
    arguments = {
        "name": "Iris Vale",
        "organization": "Northbridge Systems",
        "position": "Research Lead",
        "work_content": "系统验证",
        "team_position": 1,
        "total_words": 8000,
        "pdf_paths": [_write_pdf(tmp_path / "paper.pdf")],
    }
    arguments[field] = value

    with pytest.raises(InputValidationError, match="English|required"):
        validate_request(**arguments)


@pytest.mark.parametrize(
    "name",
    [
        "Irís O'Neil-Santos",
        "Iri\u0301s O'Neil-Santos",
    ],
)
def test_accepts_accented_and_decomposed_latin_identity_text(
    tmp_path: Path,
    name: str,
) -> None:
    request = validate_request(
        name=name,
        organization="Northbridge Systems, S.A. & Co.",
        position="Research Lead 2",
        work_content="System validation.",
        team_position=1,
        total_words=8000,
        pdf_paths=[_write_pdf(tmp_path / "paper.pdf")],
    )

    assert request.name == name


def test_preserves_organization_and_pdf_source_verbatim(tmp_path: Path) -> None:
    source_pdf = _write_pdf(tmp_path / "Original Paper.PDF")
    organization = "  Northbridge Systems, Inc.  "

    request = validate_request(
        name="Iris Vale",
        organization=organization,
        position="Research Lead",
        work_content="负责应用研究与系统验证。",
        team_position=27,
        total_words=8000,
        pdf_paths=[source_pdf],
    )

    assert request.organization == organization
    assert request.work_content == "负责应用研究与系统验证。"
    assert request.team_position == 27
    assert request.pdf_path == source_pdf
    assert request.pdf_filename == "Original Paper.PDF"


@pytest.mark.parametrize(
    ("team_position", "total_words"),
    [(0, 8000), (-1, 8000), (1, 0), (1, -1)],
)
def test_rejects_non_positive_numeric_inputs(
    tmp_path: Path,
    team_position: int,
    total_words: int,
) -> None:
    with pytest.raises(InputValidationError, match="positive"):
        validate_request(
            name="Iris Vale",
            organization="Northbridge Systems",
            position="Research Lead",
            work_content="System validation.",
            team_position=team_position,
            total_words=total_words,
            pdf_paths=[_write_pdf(tmp_path / "paper.pdf")],
        )


def test_request_and_budget_are_frozen(tmp_path: Path) -> None:
    request = validate_request(
        name="Iris Vale",
        organization="Northbridge Systems",
        position="Research Lead",
        work_content="System validation.",
        team_position=1,
        total_words=8000,
        pdf_paths=[_write_pdf(tmp_path / "paper.pdf")],
    )
    budget = allocate_word_budget(8000)

    with pytest.raises(ValidationError, match="frozen"):
        request.name = "Changed"  # type: ignore[misc]
    with pytest.raises(ValidationError, match="frozen"):
        budget.conclusion = 1  # type: ignore[misc]


def test_report_request_freezes_english_output_language(tmp_path: Path) -> None:
    request = ReportRequest(
        name="Avery Cole",
        organization="Northbridge Systems",
        position="Validation Engineer",
        work_content="Controller validation",
        team_position=1,
        total_words=1200,
        pdf_path=tmp_path / "paper.pdf",
        output_language="English",
    )

    assert request.output_language == "English"


def test_report_request_rejects_any_other_output_language(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="English"):
        ReportRequest(
            name="Avery Cole",
            organization="Northbridge Systems",
            position="Validation Engineer",
            work_content="Controller validation",
            team_position=1,
            total_words=1200,
            pdf_path=tmp_path / "paper.pdf",
            output_language="French",  # type: ignore[arg-type]
        )


def test_output_contract_is_xml_with_the_frozen_english_language() -> None:
    contract = Path("assets/prompts/common/output-contract.md").read_text(
        encoding="utf-8"
    )

    assert contract.lstrip().startswith("<output_contract>")
    assert "<selected_language>English</selected_language>" in contract
    assert contract.rstrip().endswith("</output_contract>")
