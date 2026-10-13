"""Script-based language detection for English, Hindi and Telugu queries."""
from __future__ import annotations

LANGS = {"en": "English", "hi": "Hindi", "te": "Telugu"}


def detect(text: str) -> str:
    """'hi' for Devanagari, 'te' for Telugu script, else 'en'. Mixed queries go to the majority script."""
    deva = sum(0x0900 <= ord(c) <= 0x097F for c in text)
    telu = sum(0x0C00 <= ord(c) <= 0x0C7F for c in text)
    if max(deva, telu) == 0:
        return "en"
    return "hi" if deva >= telu else "te"
