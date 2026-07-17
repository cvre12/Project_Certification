from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).parents[2]


@pytest.fixture
def skill_text() -> str:
    return (REPO_ROOT / "SKILL.md").read_text(encoding="utf-8")


def test_skill_contract_mentions_required_inputs_and_pdf_only(
    skill_text: str,
) -> None:
    for phrase in (
        "Name",
        "Company/Organization",
        "Position",
        "Work content",
        "论文PDF",
        "位序",
        "字数",
        "one PDF",
        "only the final PDF",
    ):
        assert phrase in skill_text
    assert "HTML-to-PDF" not in skill_text


def test_skill_contract_routes_through_python_and_preserves_frozen_style(
    skill_text: str,
) -> None:
    for phrase in (
        "Validate the seven inputs",
        "preflight before model work",
        "scripts/run_report.py",
        "Python is the freezing authority",
        "Typst only",
        "Never replace the selected style or skeleton during repair",
        "concise actionable error",
    ):
        assert phrase in skill_text


def test_skill_contract_records_content_and_humanizer_boundaries(
    skill_text: str,
) -> None:
    for phrase in (
        "English only",
        "all person pronouns",
        "dates or times",
        "additional organizations",
        "source metadata",
        "patent attribution",
        "Humanizer output is a candidate",
        "revalidate",
    ):
        assert phrase in skill_text


def test_skill_contract_links_every_direct_reference(skill_text: str) -> None:
    for relative_path in (
        "references/input-contract.md",
        "references/paper-use-policy.md",
        "references/report-content-rules.md",
        "references/style-migration-map.md",
    ):
        assert relative_path in skill_text
        assert (REPO_ROOT / relative_path).is_file()


def test_skill_contract_documents_exact_windows_setup_commands(
    skill_text: str,
) -> None:
    for command in (
        "winget install --id Python.Python.3.13 -e",
        "winget install --id Typst.Typst -e",
        "python -m venv .venv",
        r".\.venv\Scripts\python.exe -m pip install --upgrade pip",
        r".\.venv\Scripts\python.exe -m pip install -e .",
        "python --version",
        "typst --version",
    ):
        assert command in skill_text
    assert "does not auto-install system software" in skill_text
    assert "Git is not required for normal report generation" in skill_text


def test_skill_contract_describes_default_runtime_and_remaining_wiring_boundaries(
    skill_text: str,
) -> None:
    assert "project_report.workflow.runtime:create_services" in skill_text
    assert "PROJECT_REPORT_SECTION_MODEL_FACTORY" in skill_text
    assert "--service-factory module:function" in skill_text
    assert "OCR is not currently wired" in skill_text


def test_agent_facing_prompt_policy_is_xml_and_chunk_scoped(
    skill_text: str,
) -> None:
    assert "agent-facing prompts must use XML" in skill_text
    assert "exactly one paper chunk" in skill_text
