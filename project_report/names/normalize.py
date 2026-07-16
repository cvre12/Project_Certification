import re
import unicodedata


_SPACE_RE = re.compile(r"\s+")


def normalize_full_name(full_name: str) -> str:
    """Return the canonical storage key for a full name."""

    normalized = unicodedata.normalize("NFC", full_name)
    normalized = _SPACE_RE.sub(" ", normalized.strip())
    return normalized.casefold()
