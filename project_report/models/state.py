import hashlib
import json
from types import MappingProxyType
from typing import Any, Literal, Mapping
from uuid import uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    field_serializer,
    field_validator,
    model_validator,
)

from project_report.models.input import ReportRequest, WordBudget


SEED_CHANNELS = (
    "team_size",
    "writing_strategy",
    "style_selection",
    "geometry_placement",
)
INITIAL_HISTORY = (
    "created",
    "input_validated",
    "word_budget_frozen",
)


def canonical_json_bytes(value: BaseModel | Mapping[str, Any]) -> bytes:
    payload = value.model_dump(mode="json") if isinstance(value, BaseModel) else value
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return encoded.encode("utf-8")


def canonical_hash(value: BaseModel | Mapping[str, Any]) -> str:
    """Return the SHA-256 digest of canonical UTF-8 JSON."""

    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def derive_seed(master: int, channel: str) -> int:
    """Derive one deterministic 64-bit seed without consuming shared state."""

    if isinstance(master, bool) or not isinstance(master, int):
        raise TypeError("master seed must be an integer")
    if not isinstance(channel, str) or not channel:
        raise ValueError("channel must be a non-empty string")
    digest = hashlib.sha256(
        canonical_json_bytes({"channel": channel, "master": master})
    ).digest()
    return int.from_bytes(digest[:8], byteorder="big", signed=False)


class RunManifest(BaseModel):
    """Frozen Task 3 run state and hashes of all frozen objects."""

    model_config = ConfigDict(frozen=True)

    task_id: str
    state: Literal["word_budget_frozen"] = "word_budget_frozen"
    history: tuple[str, ...] = INITIAL_HISTORY
    request: ReportRequest
    word_budget: WordBudget
    master_seed: int
    channel_seeds: Mapping[str, int]
    frozen_hashes: Mapping[str, str]

    @field_validator("task_id")
    @classmethod
    def validate_task_id(cls, value: str) -> str:
        if not value or any(character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for character in value):
            raise ValueError("task_id may contain only letters, digits, hyphens, and underscores")
        return value

    @field_validator("channel_seeds", mode="after")
    @classmethod
    def freeze_channel_seeds(cls, value: Mapping[str, int]) -> Mapping[str, int]:
        return MappingProxyType(dict(value))

    @field_validator("frozen_hashes", mode="after")
    @classmethod
    def freeze_hashes(cls, value: Mapping[str, str]) -> Mapping[str, str]:
        return MappingProxyType(dict(value))

    @field_serializer("channel_seeds", "frozen_hashes")
    def serialize_mapping(self, value: Mapping[str, Any]) -> dict[str, Any]:
        return dict(value)

    @model_validator(mode="after")
    def validate_frozen_state(self) -> "RunManifest":
        if self.history != INITIAL_HISTORY or self.history[-1] != self.state:
            raise ValueError("history must match the exact initial state progression")
        if self.word_budget.total != self.request.total_words:
            raise ValueError("word budget must match the requested total")
        expected_seeds = {
            channel: derive_seed(self.master_seed, channel) for channel in SEED_CHANNELS
        }
        if dict(self.channel_seeds) != expected_seeds:
            raise ValueError("channel seeds must exactly match the approved channels")
        expected_hashes = {
            "input": canonical_hash(self.request),
            "word_budget": canonical_hash(self.word_budget),
        }
        if dict(self.frozen_hashes) != expected_hashes:
            raise ValueError("frozen hashes must exactly match the frozen objects")
        return self

    @classmethod
    def create(
        cls,
        request: ReportRequest,
        word_budget: WordBudget,
        master_seed: int,
        task_id: str | None = None,
    ) -> "RunManifest":
        return cls(
            task_id=task_id or uuid4().hex,
            request=request,
            word_budget=word_budget,
            master_seed=master_seed,
            channel_seeds={
                channel: derive_seed(master_seed, channel) for channel in SEED_CHANNELS
            },
            frozen_hashes={
                "input": canonical_hash(request),
                "word_budget": canonical_hash(word_budget),
            },
        )
