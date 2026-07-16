from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class DetectedEntity:
    """One bounded entity span returned by the injected local recognizer."""

    text: str
    label: str
    start: int
    end: int


class EntityRecognizer(Protocol):
    def recognize(self, text: str) -> tuple[DetectedEntity, ...]:
        raise NotImplementedError


class SpacyEntityRecognizer:
    """Local spaCy-backed recognizer with no model loading at import time."""

    def __init__(self, model_name: str = "en_core_web_sm") -> None:
        import spacy

        self._nlp = spacy.load(model_name, disable=("parser", "lemmatizer"))

    def recognize(self, text: str) -> tuple[DetectedEntity, ...]:
        return tuple(
            DetectedEntity(
                text=ent.text,
                label=ent.label_,
                start=ent.start_char,
                end=ent.end_char,
            )
            for ent in self._nlp(text).ents
            if ent.label_ in {"ORG", "PERSON", "PRODUCT"}
        )


__all__ = ["DetectedEntity", "EntityRecognizer", "SpacyEntityRecognizer"]
