"""Metin hazırlığı, küçültme ve parçalama."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_APOSTROPHES = (
    "\u2018",  # ‘
    "\u2019",  # ’
    "\u02bc",  # ʼ
)
_APOSTROPHE_TRANS = str.maketrans(dict.fromkeys(_APOSTROPHES, "'"))

# NFC tek karaktere düşürmediği ayrık noktalı küçük i
_AYRIK_NOKTALI_I = "i\u0307"

_LETTERS = (
    "a-zA-Z"
    "çğıöşüÇĞİÖŞÜ"
    "âîûÂÎÛ"
)
_LETTER_CLASS = f"[{_LETTERS}]"
_WORD_RE = re.compile(
    rf"{_LETTER_CLASS}+(?:'{_LETTER_CLASS}+)*",
)
_UPPER_RUN_DIGIT = re.compile(
    rf"[A-ZÇĞİÖŞÜ]+\d+",
)
_M_UNIT = re.compile(r"m[23³]\b")
_NUMBER_RE = re.compile(
    rf"""
    [₺$€%]?
    (?:
        \d{{1,2}}:\d{{2}}
        | \d{{1,2}}[./]\d{{1,2}}[./]\d{{2,4}}
        | \d{{1,3}}(?:\.\d{{3}})+,\d+
        | \d{{1,2}}\.\d{{2}}(?:'{_LETTER_CLASS}+)?(?![0-9.])
        | \d+(?:[xX]\d+)+
        | \d+\.\d(?![0-9.])
        | \d{{1,3}}(?:\.\d{{3}})+
        | \d+,\d+
        | \d{{2,}}\+
        | \d+[₺$€%]
        | \d+
    )
    (?:'{_LETTER_CLASS}+)*
    """,
    re.VERBOSE,
)
_PUNCT = frozenset(
    ".,?!:;…\"\"''«»()[]{}<>—–-"
)


@dataclass(frozen=True, slots=True)
class Token:
    text: str
    kind: str
    start: int
    end: int


def prepare_text(text: str) -> str:
    metin = unicodedata.normalize("NFC", text)
    return metin.translate(_APOSTROPHE_TRANS)


def lower_tr(text: str) -> str:
    metin = prepare_text(text)
    metin = metin.replace(_AYRIK_NOKTALI_I, "i")
    metin = metin.replace("I", "ı").replace("İ", "i")
    return metin.lower()


def tokenize(text: str) -> list[Token]:
    if not text:
        return []

    prepared = prepare_text(text)
    sonuc: list[Token] = []
    i = 0
    n = len(prepared)

    while i < n:
        if prepared[i].isspace():
            i += 1
            continue

        kalan = prepared[i:]

        m = _M_UNIT.match(kalan)
        if m:
            parca = m.group(0)
            sonuc.append(Token(parca, "word", i, i + len(parca)))
            i += len(parca)
            continue

        m = _UPPER_RUN_DIGIT.match(kalan)
        if m:
            parca = m.group(0)
            sonuc.append(Token(parca, "word", i, i + len(parca)))
            i += len(parca)
            continue

        m = _WORD_RE.match(kalan)
        if m:
            parca = m.group(0)
            sonuc.append(Token(parca, "word", i, i + len(parca)))
            i += len(parca)
            continue

        m = _NUMBER_RE.match(kalan)
        if m:
            parca = m.group(0)
            sonuc.append(Token(parca, "number", i, i + len(parca)))
            i += len(parca)
            continue

        if prepared[i] in _PUNCT:
            sonuc.append(Token(prepared[i], "punct", i, i + 1))
            i += 1
            continue

        sonuc.append(Token(prepared[i], "symbol", i, i + 1))
        i += 1

    return sonuc