"""Offline natural-language processing boundaries for report validation."""

from project_report.nlp.entities import (
    DetectedEntity,
    EntityRecognizer,
    SpacyEntityRecognizer,
)

__all__ = ["DetectedEntity", "EntityRecognizer", "SpacyEntityRecognizer"]
