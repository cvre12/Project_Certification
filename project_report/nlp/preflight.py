from __future__ import annotations

from dataclasses import dataclass
import importlib.metadata

from project_report.config import NLP_MODEL_NAME, NLP_MODEL_VERSION


class NlpRuntimeError(RuntimeError):
    """Raised when the audited local NLP model is absent or mismatched."""


@dataclass(frozen=True, slots=True)
class NlpRuntime:
    model_name: str
    model_version: str


def verify_nlp_runtime() -> NlpRuntime:
    """Fail closed unless the exact audited spaCy model distribution is installed."""

    try:
        installed_version = importlib.metadata.version("en-core-web-sm")
    except importlib.metadata.PackageNotFoundError as exc:
        raise NlpRuntimeError(
            f"en-core-web-sm {NLP_MODEL_VERSION} must be installed"
        ) from exc
    if installed_version != NLP_MODEL_VERSION:
        raise NlpRuntimeError(
            "en-core-web-sm version mismatch: "
            f"expected {NLP_MODEL_VERSION}, found {installed_version}"
        )
    return NlpRuntime(
        model_name=NLP_MODEL_NAME,
        model_version=installed_version,
    )


__all__ = ["NlpRuntime", "NlpRuntimeError", "verify_nlp_runtime"]
