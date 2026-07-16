from __future__ import annotations

import sys
from types import SimpleNamespace

from project_report.nlp.entities import DetectedEntity, SpacyEntityRecognizer


class _FakeEntity:
    def __init__(self, text: str, label: str, start: int, end: int) -> None:
        self.text = text
        self.label_ = label
        self.start_char = start
        self.end_char = end


class _FakeNlp:
    def __call__(self, text: str) -> SimpleNamespace:
        return SimpleNamespace(
            ents=(
                _FakeEntity("Google", "ORG", text.index("Google"), text.index("Google") + 6),
                _FakeEntity("Iris Vale", "PERSON", text.index("Iris Vale"), text.index("Iris Vale") + 9),
                _FakeEntity("Google Cloud", "PRODUCT", text.index("Google Cloud"), text.index("Google Cloud") + 12),
                _FakeEntity("London", "GPE", text.index("London"), text.index("London") + 6),
            )
        )


def test_spacy_entity_recognizer_loads_the_pinned_default_model_lazily(
    monkeypatch,
) -> None:
    calls: list[tuple[str, tuple[str, ...]]] = []

    def fake_load(model_name: str, *, disable: tuple[str, ...]) -> _FakeNlp:
        calls.append((model_name, disable))
        return _FakeNlp()

    monkeypatch.setitem(sys.modules, "spacy", SimpleNamespace(load=fake_load))

    recognizer = SpacyEntityRecognizer()

    assert calls == [("en_core_web_sm", ("parser", "lemmatizer"))]
    assert recognizer.recognize(
        "Google assigned Iris Vale to Google Cloud in London."
    ) == (
        DetectedEntity(text="Google", label="ORG", start=0, end=6),
        DetectedEntity(text="Iris Vale", label="PERSON", start=16, end=25),
        DetectedEntity(text="Google Cloud", label="PRODUCT", start=29, end=41),
    )


def test_spacy_entity_recognizer_accepts_an_explicit_model_name(monkeypatch) -> None:
    calls: list[str] = []

    def fake_load(model_name: str, *, disable: tuple[str, ...]) -> _FakeNlp:
        calls.append(model_name)
        return _FakeNlp()

    monkeypatch.setitem(sys.modules, "spacy", SimpleNamespace(load=fake_load))

    SpacyEntityRecognizer(model_name="custom_model")

    assert calls == ["custom_model"]
