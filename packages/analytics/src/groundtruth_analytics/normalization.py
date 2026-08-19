"""Provider-neutral exact string normalization utilities."""

from __future__ import annotations

import re
import unicodedata

_LEGAL_SUFFIX_PATTERNS = (
    ("SOCIEDAD", "ANONIMA"),
    ("SOCIEDAD", "DE", "RESPONSABILIDAD", "LIMITADA"),
    ("S", "A"),
    ("S", "R", "L"),
    ("SA",),
    ("SRL",),
    ("LTDA",),
    ("LIMITADA",),
    ("EAS",),
)
_BUSINESS_PREFIXES = (("M", "S"),)


def normalize_string(value: str) -> str:
    """Normalize Unicode, case, punctuation, and whitespace without fuzzy logic."""

    decomposed = unicodedata.normalize("NFKD", value)
    without_marks = "".join(
        character for character in decomposed if not unicodedata.combining(character)
    )
    alphanumeric = re.sub(r"[^A-Za-z0-9]+", " ", without_marks)
    return " ".join(alphanumeric.upper().split())


def normalize_identifier(value: str) -> str:
    """Normalize registration identifiers for exact comparison only."""

    return "".join(character for character in normalize_string(value) if character.isalnum())


def legal_name_key(value: str) -> str:
    """Remove a conservative list of business wrappers and legal suffixes."""

    tokens = normalize_string(value).split()
    changed = True
    while tokens and changed:
        changed = False
        for prefix in _BUSINESS_PREFIXES:
            if tuple(tokens[: len(prefix)]) == prefix:
                tokens = tokens[len(prefix) :]
                changed = True
                break
    changed = True
    while tokens and changed:
        changed = False
        for suffix in _LEGAL_SUFFIX_PATTERNS:
            if tuple(tokens[-len(suffix) :]) == suffix:
                tokens = tokens[: -len(suffix)]
                changed = True
                break
    return " ".join(tokens)
