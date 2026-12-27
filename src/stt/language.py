"""
English Language and Text Formatting Utilities for SecureGaze.
Enforces English-only speech, typing, and command processing.
"""


def format_typed_text(text: str) -> str:
    """Formats English typed text with standard trailing space for word-by-word dictation."""
    trimmed = text.strip()
    if not trimmed:
        return ""
    return trimmed + " "


def is_ascii_english(text: str) -> bool:
    """Returns True if the string contains only ASCII characters (standard English text)."""
    return all(ord(c) < 128 for c in text)


def has_devanagari(text: str) -> bool:
    """True if string contains Hindi/Devanagari Unicode codepoints."""
    return any(0x0900 <= ord(c) <= 0x097F for c in text)


def has_non_latin(text: str) -> bool:
    """True if string contains non-Latin characters (Arabic, Chinese, Cyrillic, etc.)."""
    return any(c.isalpha() and ord(c) > 0x024F for c in text)
