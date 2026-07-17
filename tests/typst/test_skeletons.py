from __future__ import annotations

from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[2]
SKELETONS = ROOT / "assets" / "typst" / "skeletons"
EXPECTED_SKELETONS = (
    "academic_journal",
    "technical_whitepaper",
    "consulting_report",
    "editorial_feature",
    "saas_documentation",
    "premium_proposal",
    "annual_report",
    "strategy_memo",
    "engineering_dossier",
    "brochure_report",
)


def test_exactly_ten_report_skeleton_assets_exist() -> None:
    actual = tuple(
        sorted(
            path.stem
            for path in SKELETONS.glob("*.typ")
            if path.stem != "common"
        )
    )

    assert actual == tuple(sorted(EXPECTED_SKELETONS))


def test_every_skeleton_exports_the_closed_render_report_contract() -> None:
    for skeleton in EXPECTED_SKELETONS:
        source = (SKELETONS / f"{skeleton}.typ").read_text(encoding="utf-8")
        assert re.search(r"#let render-report\(document, style\)\s*=", source)
        assert f'"{skeleton}"' in source
        assert "random" not in source.lower()
        assert "fallback" not in source.lower()


def test_skeleton_layer_keeps_full_width_and_column_boundaries_explicit() -> None:
    common = (SKELETONS / "common.typ").read_text(encoding="utf-8")

    assert "render-cover(" in common
    assert "render-section-opening(" in common
    assert "render-summary(" in common
    assert "render-table(" in common
    assert "render-team-section(" in common
    assert "body-flow(style" in common
    assert "body-flow(style, render-summary" not in common
    assert "body-flow(style, render-table" not in common
    assert "body-flow(style, render-team-section" not in common
