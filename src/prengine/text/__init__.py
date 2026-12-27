"""Metin normalizasyonu ve heceleme arayüzü."""

from __future__ import annotations

from prengine.text.g2p import word_to_phones
from prengine.text.syllables import syllabify
from prengine.text.tokens import lower_tr, prepare_text, tokenize

__all__ = ["normalize_text", "to_ipa", "syllabify", "word_to_phones"]


def normalize_text(text: str) -> str:
    return lower_tr(text)


def to_ipa(text: str, stress: bool = True) -> str:
    del stress
    prepared = prepare_text(text)
    parcalar = tokenize(text)
    if not parcalar:
        return lower_tr(prepared)

    bolumler: list[str] = []
    son = 0
    for p in parcalar:
        bolumler.append(prepared[son : p.start])
        if p.kind == "word":
            bolumler.append("".join(word_to_phones(p.text)))
        else:
            bolumler.append(p.text)
        son = p.end
    bolumler.append(prepared[son:])
    return "".join(bolumler)