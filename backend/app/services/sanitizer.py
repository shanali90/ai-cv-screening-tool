"""Centralized string and data sanitization service.

Removes PostgreSQL-illegal NUL characters (\\x00), control characters,
lone surrogates, and private-use area icon-font characters (\\uf000-\\uf8ff).
"""

import re
from typing import Any

# Match ASCII control characters except \t (0x09), \n (0x0A), and \r (0x0D)
_CONTROL_CHARS_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# Match lone surrogates (Python unicode surrogate range)
_SURROGATES_PATTERN = re.compile(r"[\ud800-\udfff]")

# Match Private Use Area (PUA) icon font characters (e.g. FontAwesome, Material Icons)
_PUA_ICONS_PATTERN = re.compile(r"[\uf000-\uf8ff\U000f0000-\U000ffffd\U00100000-\U0010fffd]")


def sanitize_text(text: Any) -> str:
    """Sanitize a text string for safe database storage and processing.

    - Removes \\x00 (NUL byte) which PostgreSQL strictly rejects.
    - Removes illegal control characters while preserving \\n, \\t, and \\r.
    - Strips lone surrogates that cause Unicode encoding errors.
    - Normalizes/replaces Private Use Area icon-font characters (\\uf000-\\uf8ff) with space.
    """
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)

    # 1. Strip NUL and non-whitespace control characters
    s = _CONTROL_CHARS_PATTERN.sub("", text)

    # 2. Strip lone surrogates
    s = _SURROGATES_PATTERN.sub("", s)

    # 3. Replace icon-font PUA characters with space so words/numbers do not fuse
    s = _PUA_ICONS_PATTERN.sub(" ", s)

    return s


def sanitize_data(data: Any) -> Any:
    """Recursively sanitize nested data structures (dicts, lists, tuples, strings).

    Ensures all dictionary keys and string values are thoroughly sanitized
    before database persistence or serialization.
    """
    if isinstance(data, str):
        return sanitize_text(data)
    elif isinstance(data, dict):
        return {
            sanitize_text(str(k)): sanitize_data(v)
            for k, v in data.items()
        }
    elif isinstance(data, list):
        return [sanitize_data(item) for item in data]
    elif isinstance(data, tuple):
        return tuple(sanitize_data(item) for item in data)
    elif isinstance(data, set):
        return {sanitize_data(item) for item in data}
    return data
