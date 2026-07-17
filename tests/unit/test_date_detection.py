from __future__ import annotations

import pytest

from project_report.validation.dates import detect_forbidden_dates


@pytest.mark.parametrize(
    "text",
    (
        "June 2025",
        "FY2026",
        "FY 26",
        "Q3",
        "Updated on 2025-06-01",
        "Updated on 06/01/2025",
        "Months 1-6",
        "Month 2",
        "during September",
        "the third quarter",
        "at 14:30",
        "next week",
    ),
)
def test_date_detector_rejects_temporal_text(text: str) -> None:
    matches = detect_forbidden_dates(text)

    assert matches
    assert matches[0].text
    assert matches[0].kind


@pytest.mark.parametrize(
    "text",
    (
        "Latency remains below 20 ms with 128 channels.",
        "The interface uses 16-bit samples and 4 lanes.",
        "A Q3 transistor and FY connector are technical identifiers.",
        "The matrix is 2025 by 6 elements.",
        "Version 2025.6 is an internal build identifier.",
    ),
)
def test_numeric_metrics_and_identifiers_are_not_dates(text: str) -> None:
    assert detect_forbidden_dates(text) == ()


def test_date_matches_are_stable_and_source_ordered() -> None:
    matches = detect_forbidden_dates("Q2 review occurred before June 2025.")

    assert tuple(match.kind for match in matches) == ("quarter", "month_year")
    assert tuple(match.text for match in matches) == ("Q2", "June 2025")
