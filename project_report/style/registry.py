from __future__ import annotations

import json
from pathlib import Path

from project_report.style.models import StyleRegistry


def load_style_registry(path: Path) -> StyleRegistry:
    """Load and validate one generated style-registry asset."""

    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise TypeError(f"style registry asset must be a JSON object: {path}")
    return StyleRegistry.model_validate(payload)
