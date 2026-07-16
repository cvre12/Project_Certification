import re
import unicodedata


_SPACE_RE = re.compile(r"\s+")


def normalize_name_part(name_part: str) -> str:
    """Return the canonical comparison key for one name part."""

    return unicodedata.normalize("NFC", name_part).casefold()


def normalize_full_name(full_name: str) -> str:
    """Return the canonical storage key for a full name."""

    normalized = unicodedata.normalize("NFC", full_name)
    normalized = _SPACE_RE.sub(" ", normalized.strip())
    return normalize_name_part(normalized)
