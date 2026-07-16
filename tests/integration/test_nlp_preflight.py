from importlib import metadata
from pathlib import Path

import pytest

from project_report.config import NLP_MODEL_NAME, NLP_MODEL_VERSION
from project_report.nlp.entities import SpacyEntityRecognizer
from project_report.nlp.preflight import NlpRuntimeError, verify_nlp_runtime


def test_project_declares_the_pinned_offline_nlp_dependencies() -> None:
    pyproject = Path("pyproject.toml").read_text(encoding="utf-8")

    assert '"spacy>=3.8,<3.9",' in pyproject
    assert (
        '"en-core-web-sm @ '
        "https://github.com/explosion/spacy-models/releases/download/"
        'en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl",'
    ) in pyproject


def test_nlp_runtime_constants_are_frozen_to_the_audited_model() -> None:
    assert NLP_MODEL_NAME == "en_core_web_sm"
    assert NLP_MODEL_VERSION == "3.8.0"


def test_verify_nlp_runtime_reports_the_installed_pinned_model() -> None:
    runtime = verify_nlp_runtime()

    assert runtime.model_name == "en_core_web_sm"
    assert runtime.model_version == "3.8.0"
    assert metadata.version("en-core-web-sm") == "3.8.0"


def test_verify_nlp_runtime_fails_closed_for_a_model_version_mismatch(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "project_report.nlp.preflight.importlib.metadata.version",
        lambda distribution: "3.8.1",
    )

    with pytest.raises(NlpRuntimeError, match="3.8.0"):
        verify_nlp_runtime()


def test_verify_nlp_runtime_fails_closed_when_the_model_is_missing(
    monkeypatch,
) -> None:
    def missing_model(distribution: str) -> str:
        raise metadata.PackageNotFoundError(distribution)

    monkeypatch.setattr(
        "project_report.nlp.preflight.importlib.metadata.version",
        missing_model,
    )

    with pytest.raises(NlpRuntimeError, match="must be installed"):
        verify_nlp_runtime()


def test_pinned_spacy_model_loads_and_detects_an_external_organization() -> None:
    recognizer = SpacyEntityRecognizer()

    entities = recognizer.recognize("Google supports validation.")

    assert any(entity.text == "Google" and entity.label == "ORG" for entity in entities)
