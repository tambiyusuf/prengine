"""Metin normalizasyonu ve heceleme arayüzü."""

from __future__ import annotations

from prengine.text.syllables import syllabify
from prengine.text.tokens import lower_tr

__all__ = ["normalize_text", "to_ipa", "syllabify"]


def normalize_text(text: str) -> str:
    return lower_tr(text)


def to_ipa(text: str, stress: bool = True) -> str:
    del stress
    return lower_tr(text)