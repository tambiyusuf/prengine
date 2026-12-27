"""Metin normalizasyonu ve heceleme arayüzü."""

from __future__ import annotations

from prengine.text.g2p import phones_to_string, syllable_phones, word_to_phones
from prengine.text.numbers import int_to_words, normalize_numbers_in_text
from prengine.text.stress import add_stress, stressed_syllable
from prengine.text.syllables import syllabify
from prengine.text.tokens import lower_tr, prepare_text, tokenize

__all__ = ["normalize_text", "to_ipa", "syllabify", "word_to_phones", "add_stress"]


def normalize_text(text: str) -> str:
    return normalize_numbers_in_text(text)


def _word_to_ipa(word: str, stress: bool) -> str:
    chunks = syllable_phones(word)
    if not chunks:
        return ""
    if not stress:
        flat = [p for syl in chunks for p in syl]
        return phones_to_string(flat)
    idx = stressed_syllable(word)
    parts: list[str] = []
    for i, syl in enumerate(chunks):
        if i == idx:
            parts.append("ˈ")
        parts.extend(syl)
    return phones_to_string(parts)


def to_ipa(text: str, stress: bool = True) -> str:
    prepared = prepare_text(text)
    parcalar = tokenize(text)
    if not parcalar:
        return lower_tr(prepared)

    bolumler: list[str] = []
    son = 0
    for p in parcalar:
        bolumler.append(prepared[son : p.start])
        if p.kind == "word":
            bolumler.append(_word_to_ipa(p.text, stress))
        else:
            bolumler.append(p.text)
        son = p.end
    bolumler.append(prepared[son:])
    return "".join(bolumler)