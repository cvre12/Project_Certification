from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from pydantic import BaseModel, ConfigDict, field_validator


_Key = TypeVar("_Key")
_Value = TypeVar("_Value")


class FrozenDict(dict[_Key, _Value]):
    """A JSON-serializable dictionary that rejects in-place mutation."""

    @staticmethod
    def _immutable(*args: object, **kwargs: object) -> None:
        raise TypeError("style registry mappings are immutable")

    __setitem__ = _immutable
    __delitem__ = _immutable
    __ior__ = _immutable
    clear = _immutable
    pop = _immutable
    popitem = _immutable
    setdefault = _immutable
    update = _immutable


def _deep_freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return FrozenDict(
            (key, _deep_freeze(item)) for key, item in value.items()
        )
    if isinstance(value, list | tuple):
        return tuple(_deep_freeze(item) for item in value)
    return value


class SkeletonProfile(BaseModel):
    """One legacy skeleton and its ordered selection pools."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    guidance: str
    toc_policy: str
    titles: tuple[str, ...]
    sections: tuple[str, ...]
    section_shells: tuple[str, ...]
    covers: tuple[str, ...]
    summaries: tuple[str, ...]
    dividers: tuple[str, ...]
    lists: tuple[str, ...]
    tables: tuple[str, ...]
    rhythms: tuple[str, ...]
    typographies: tuple[str, ...]
    palettes: tuple[str, ...]


class StyleRegistry(BaseModel):
    """Immutable typed view of the complete Dify registration payload."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    title_systems: dict[str, str]
    section_openings: dict[str, str]
    section_shells: dict[str, str]
    cover_layouts: dict[str, str]
    summary_treatments: dict[str, str]
    divider_systems: dict[str, str]
    list_treatments: dict[str, str]
    table_styles: dict[str, str]
    spacing_rhythms: dict[str, str]
    page_side_margins: dict[str, str]
    typography_modes: dict[str, str]
    font_families: tuple[str, ...]
    title_decoration_modes: dict[str, str]
    restrained_geometry_motifs: dict[str, str]
    subtitle_modes: dict[str, str]
    palettes: dict[str, dict[str, str]]
    skeleton_profiles: dict[str, SkeletonProfile]
    style_id_fields: tuple[str, ...]
    public_output_fields: tuple[str, ...]
    raw_compatibility: dict[str, object]

    @field_validator(
        "title_systems",
        "section_openings",
        "section_shells",
        "cover_layouts",
        "summary_treatments",
        "divider_systems",
        "list_treatments",
        "table_styles",
        "spacing_rhythms",
        "page_side_margins",
        "typography_modes",
        "title_decoration_modes",
        "restrained_geometry_motifs",
        "subtitle_modes",
        mode="after",
    )
    @classmethod
    def freeze_text_mappings(cls, value: dict[str, str]) -> dict[str, str]:
        return FrozenDict(value)

    @field_validator("palettes", mode="after")
    @classmethod
    def freeze_palettes(
        cls, value: dict[str, dict[str, str]]
    ) -> dict[str, dict[str, str]]:
        return FrozenDict(
            (name, FrozenDict(colors)) for name, colors in value.items()
        )

    @field_validator("skeleton_profiles", mode="after")
    @classmethod
    def freeze_skeleton_profiles(
        cls, value: dict[str, SkeletonProfile]
    ) -> dict[str, SkeletonProfile]:
        return FrozenDict(value)

    @field_validator("raw_compatibility", mode="after")
    @classmethod
    def freeze_raw_compatibility(
        cls, value: dict[str, object]
    ) -> dict[str, object]:
        return _deep_freeze(value)
