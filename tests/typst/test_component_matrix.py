from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import subprocess

import fitz
import pytest

from project_report.style.assembler import assemble_style
from project_report.style.registry import load_style_registry
from project_report.style.selector import select_style
from project_report.typst.serialize import serialize_style


ROOT = Path(__file__).resolve().parents[2]
TYPST_ASSETS = ROOT / "assets" / "typst"


@pytest.fixture(scope="module")
def style_registry():
    return load_style_registry(ROOT / "assets" / "style" / "registry.json")


def _base_style(style_registry):
    return assemble_style(
        style_registry,
        select_style(style_registry, seed=0),
    ).model_copy(
        update={
            "font_family": "Arial",
            "body_column_mode": "single_column",
            "title_decoration_mode": "none",
            "title_system": "centered_masthead",
            "cover_layout": "journal_cover",
            "section_opening": "thin_rules",
            "section_shell": "pure_flow",
            "summary_treatment": "none",
            "divider_system": "hairline",
            "list_treatment": "classic_bullets",
            "table_style": "academic_minimal",
        }
    )


@dataclass(frozen=True)
class CompileFailure:
    group: str
    token: str
    diagnostic: str


class TypstProbeRunner:
    def __init__(self, tmp_path: Path, registry) -> None:
        self.root = tmp_path
        self.registry = registry
        shutil.copytree(TYPST_ASSETS, self.root / "typst")

    def _compile(self, name: str, style, imports: str, body: str):
        probe = self.root / name
        probe.mkdir()
        (probe / "style.typ").write_text(
            serialize_style(style), encoding="utf-8"
        )
        main = probe / "main.typ"
        main.write_text(
            "\n".join(
                (
                    '#import "../typst/base/page.typ": configure-page',
                    '#import "../typst/base/typography.typ": configure-typography',
                    '#import "../typst/base/colors.typ": configure-colors',
                    '#import "style.typ": project-style',
                    imports,
                    '#show: configure-page(project-style)',
                    '#show: configure-typography(project-style)',
                    '#show: configure-colors(project-style)',
                    body,
                )
            ),
            encoding="utf-8",
        )
        output = probe / "main.pdf"
        result = subprocess.run(
            [
                "typst",
                "compile",
                "--root",
                str(self.root),
                str(main),
                str(output),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        return result, output

    def _probe(self, group: str, token: str):
        style = _base_style(self.registry).model_copy(update={group: token})
        if group == "title_decoration_mode" and token == "restrained_geometry":
            style = style.model_copy(
                update={
                    "restrained_geometry_motif": "hairline",
                    "restrained_geometry_placement": "below_title_start",
                }
            )
        safe_name = f"{group}-{token}".replace("_", "-")
        if group in {
            "title_system",
            "title_decoration_mode",
            "subtitle_mode",
            "title_scale_mode",
            "title_alignment_mode",
            "title_surface_mode",
            "title_container_mode",
            "title_accent_mode",
            "title_case_mode",
        }:
            return self._compile(
                safe_name,
                style,
                '#import "../typst/titles/title-systems.typ": render-document-title',
                '#render-document-title("A Wrap-Safe Project Title", "Bounded subtitle", project-style)',
            )
        if group in {"cover_layout", "cover_frame_mode"}:
            return self._compile(
                safe_name,
                style,
                '#import "../typst/covers/layouts.typ": render-cover',
                '#render-cover("Project Title", "Project subtitle", "Prepared report", project-style)',
            )
        if group == "section_opening":
            return self._compile(
                safe_name,
                style,
                '#import "../typst/sections/openings.typ": render-section-opening',
                '#render-section-opening("02", "Technical solution", project-style)',
            )
        if group == "section_shell":
            return self._compile(
                safe_name,
                style,
                '#import "../typst/sections/shells.typ": render-section-shell',
                '#render-section-shell([Flow-safe section body.], project-style)',
            )
        if group == "summary_treatment":
            return self._compile(
                safe_name,
                style,
                '#import "../typst/content/summaries.typ": render-summary',
                '#render-summary("A concise bounded summary.", project-style)',
            )
        if group == "divider_system":
            return self._compile(
                safe_name,
                style,
                '#import "../typst/sections/dividers.typ": render-divider',
                '#render-divider("Evidence", project-style)',
            )
        if group == "list_treatment":
            return self._compile(
                safe_name,
                style,
                '#import "../typst/content/lists.typ": render-list',
                '#render-list(("First bounded item", "Second bounded item"), project-style)',
            )
        if group == "table_style":
            return self._compile(
                safe_name,
                style,
                '#import "../typst/content/tables.typ": render-table',
                '#render-table(("Item", "Result"), (("Alpha", "Complete"), ("Beta", "Pending")), project-style)',
            )
        raise AssertionError(f"unsupported probe group: {group}")

    def compile_all(self, token_groups) -> list[CompileFailure]:
        failures: list[CompileFailure] = []
        for group, tokens in token_groups.items():
            if group == "restrained_geometry_motif":
                for motif in tokens:
                    for placement in self.registry.raw_compatibility[
                        "geometry_motif_placement_pools"
                    ][motif]:
                        style = _base_style(self.registry).model_copy(
                            update={
                                "title_decoration_mode": "restrained_geometry",
                                "restrained_geometry_motif": motif,
                                "restrained_geometry_placement": placement,
                            }
                        )
                        result, _ = self._compile(
                            f"motif-{motif}-{placement}",
                            style,
                            '#import "../typst/geometry/motifs.typ": render-geometry-motif',
                            f'#render-geometry-motif("{motif}", "{placement}", project-style)',
                        )
                        if result.returncode != 0:
                            failures.append(
                                CompileFailure(
                                    group,
                                    f"{motif}@{placement}",
                                    result.stderr,
                                )
                            )
                            return failures
                continue
            for token in tokens:
                result, _ = self._probe(group, token)
                if result.returncode != 0:
                    failures.append(
                        CompileFailure(group, token, result.stderr)
                    )
                    return failures
        return failures


@pytest.fixture
def typst_probe_runner(tmp_path: Path, style_registry):
    return TypstProbeRunner(tmp_path, style_registry)


def test_every_style_token_has_a_typst_probe(
    style_registry, typst_probe_runner
) -> None:
    token_groups = {
        "title_system": style_registry.title_systems,
        "cover_layout": style_registry.cover_layouts,
        "restrained_geometry_motif": style_registry.restrained_geometry_motifs,
        "section_opening": style_registry.section_openings,
        "section_shell": style_registry.section_shells,
        "summary_treatment": style_registry.summary_treatments,
        "divider_system": style_registry.divider_systems,
        "list_treatment": style_registry.list_treatments,
        "table_style": style_registry.table_styles,
        "title_decoration_mode": style_registry.title_decoration_modes,
        "subtitle_mode": style_registry.subtitle_modes,
        "title_scale_mode": style_registry.raw_compatibility["title_scale_modes"],
        "title_alignment_mode": style_registry.raw_compatibility["title_alignment_modes"],
        "title_surface_mode": style_registry.raw_compatibility["title_surface_modes"],
        "title_container_mode": style_registry.raw_compatibility["title_container_modes"],
        "cover_frame_mode": style_registry.raw_compatibility["cover_frame_modes"],
        "title_accent_mode": style_registry.raw_compatibility["title_accent_modes"],
        "title_case_mode": style_registry.raw_compatibility["title_case_modes"],
    }

    failures = typst_probe_runner.compile_all(token_groups)

    assert failures == []


def test_team_table_uses_role_column_only_when_required_and_explicit(
    style_registry, typst_probe_runner
) -> None:
    style = _base_style(style_registry)
    imports = '#import "../typst/content/team-table.typ": render-team-table'
    cases = (
        (
            "three-columns",
            "(role-required: true, members: ((full-name: \"Iris Vale\", role: \"Lead\", responsibilities: \"Validation\"),))",
            True,
        ),
        (
            "two-columns-disabled",
            "(role-required: false, members: ((full-name: \"Iris Vale\", role: \"Lead\", responsibilities: \"Validation\"),))",
            False,
        ),
        (
            "two-columns-missing-role",
            "(role-required: true, members: ((full-name: \"Iris Vale\", role: none, responsibilities: \"Validation\"),))",
            False,
        ),
    )
    for name, team, role_visible in cases:
        result, output = typst_probe_runner._compile(
            name,
            style,
            imports,
            f"#render-team-table({team}, project-style)",
        )
        assert result.returncode == 0, result.stderr
        with fitz.open(output) as document:
            visible = "\n".join(page.get_text() for page in document)
        assert ("Role" in visible) is role_visible
        assert "role-required" not in visible
        assert "role_required" not in visible


@pytest.mark.parametrize(
    ("group", "token"),
    (
        ("title_system", "unknown_title"),
        ("cover_layout", "unknown_cover"),
        ("section_opening", "unknown_opening"),
        ("section_shell", "unknown_shell"),
        ("summary_treatment", "unknown_summary"),
        ("divider_system", "unknown_divider"),
        ("list_treatment", "unknown_list"),
        ("table_style", "unknown_table"),
        ("title_decoration_mode", "unknown_decoration"),
        ("subtitle_mode", "unknown_subtitle"),
        ("title_scale_mode", "unknown_scale"),
        ("title_alignment_mode", "unknown_alignment"),
        ("title_surface_mode", "unknown_surface"),
        ("title_container_mode", "unknown_container"),
        ("cover_frame_mode", "unknown_frame"),
        ("title_accent_mode", "unknown_accent"),
        ("title_case_mode", "unknown_case"),
    ),
)
def test_unknown_style_tokens_panic(
    style_registry, typst_probe_runner, group: str, token: str
) -> None:
    result, _ = typst_probe_runner._probe(group, token)

    assert result.returncode != 0
    assert "unknown" in result.stderr.lower()


def test_unknown_geometry_motif_and_placement_panic(
    style_registry, typst_probe_runner
) -> None:
    style = _base_style(style_registry)
    imports = '#import "../typst/geometry/motifs.typ": render-geometry-motif'
    for name, motif, placement in (
        ("unknown-motif", "unknown-motif", "below_title_start"),
        ("unknown-placement", "hairline", "unknown-placement"),
        ("invalid-motif-placement", "hairline", "title_side_start"),
    ):
        result, _ = typst_probe_runner._compile(
            name,
            style,
            imports,
            f'#render-geometry-motif("{motif}", "{placement}", project-style)',
        )
        assert result.returncode != 0
        assert "unknown" in result.stderr.lower() or "invalid" in result.stderr.lower()


def test_primary_title_has_one_geometry_render_path() -> None:
    decorations = (TYPST_ASSETS / "titles" / "decorations.typ").read_text(
        encoding="utf-8"
    )
    title_systems = (TYPST_ASSETS / "titles" / "title-systems.typ").read_text(
        encoding="utf-8"
    )

    assert decorations.count("render-geometry-motif(") == 1
    assert "render-geometry-motif(" not in title_systems


def test_visual_components_forbid_absolute_and_negative_flow_hacks() -> None:
    component_sources = "\n".join(
        path.read_text(encoding="utf-8")
        for path in TYPST_ASSETS.rglob("*.typ")
        if "base" not in path.parts
    )

    for forbidden in ("place", "move", "translate"):
        assert re.search(rf"(?<![\w-]){forbidden}\(", component_sources) is None
    for forbidden in ("margin: -", "inset: -", "above: -", "below: -"):
        assert forbidden not in component_sources
