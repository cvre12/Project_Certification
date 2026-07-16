from __future__ import annotations


_CONTENT_ESCAPE_CODEPOINTS = frozenset('#[]{}"\\*_$@<>`')


def _typst_string(value: str, *, obscure_markup: bool = False) -> str:
    """Return one Typst string literal, never executable Typst content."""

    if not isinstance(value, str):
        raise TypeError("Typst string values must be str instances")

    encoded: list[str] = []
    for character in value:
        if obscure_markup and character in _CONTENT_ESCAPE_CODEPOINTS:
            encoded.append(f"\\u{{{ord(character):x}}}")
        elif character == "\\":
            encoded.append("\\\\")
        elif character == '"':
            encoded.append('\\"')
        elif character == "\n":
            encoded.append("\\n")
        elif character == "\r":
            encoded.append("\\r")
        elif character == "\t":
            encoded.append("\\t")
        elif ord(character) < 0x20:
            encoded.append(f"\\u{{{ord(character):x}}}")
        else:
            encoded.append(character)
    return f'"{"".join(encoded)}"'


def typst_text(value: str) -> str:
    """Serialize untrusted text as inert Typst content.

    The content block contains only a fixed ``text`` call. User-controlled
    characters live in a string data value, so markup, imports, paths, labels,
    and code directives cannot become Typst syntax.
    """

    return f"[#text({_typst_string(value, obscure_markup=True)})]"
