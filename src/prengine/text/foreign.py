"""Türkçede olmayan harf ve işaretler."""

from __future__ import annotations

import unicodedata

from prengine.text.tokens import prepare_text

_TURKISH = frozenset("çğıöşüâîûÇĞİÖŞÜÂÎÛ")
# ayrıştırınca Türkçe karşılığı çıkmayan harfler
_SPECIAL = {
    "ß": "ss",
    "æ": "e",
    "Æ": "E",
    "ø": "ö",
    "Ø": "Ö",
    "ł": "l",
    "Ł": "L",
    "đ": "d",
    "Đ": "D",
    "ä": "e",
    "Ä": "E",
    "ə": "e",
    "Ə": "E",
}


def fold_letters(text: str) -> str:
    """café → cafe, Strauß → Strauss. Türkçe harflere dokunmaz."""
    if text.isascii():
        return text
    out: list[str] = []
    for ch in prepare_text(text):
        if ch.isascii() or ch in _TURKISH:
            out.append(ch)
        elif ch in _SPECIAL:
            out.append(_SPECIAL[ch])
        else:
            base = unicodedata.normalize("NFD", ch)[0]
            out.append(base if base.isascii() and base.isalpha() else ch)
    return "".join(out)


def unknown_symbols(text: str) -> list[tuple[str, int]]:
    """Okunamayan işaretler ve yerleri: emoji, başka alfabeler, © gibi simgeler."""
    out: list[tuple[str, int]] = []
    for i, ch in enumerate(text):
        folded = fold_letters(ch)
        if folded.isascii() or all(c in _TURKISH for c in folded):
            continue
        # yazı tipi seçici, birleştirici gibi görünmeyenler sayılmaz
        if ch.isspace() or unicodedata.category(ch)[0] in "PMCN" or ch in "₺€°×÷²³½¼¾":
            continue
        out.append((ch, i))
    return out


def drop_unknown(text: str) -> str:
    bad = {i for _, i in unknown_symbols(text)}
    if not bad:
        return text
    kept = "".join(
        ch for i, ch in enumerate(text) if i not in bad and ch not in "\ufe0f\u200d"
    )
    return " ".join(kept.split())
