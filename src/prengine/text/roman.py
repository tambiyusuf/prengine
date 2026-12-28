"""Roma rakamı (yalnızca I, V, X); sıra okunuşu numbers.ordinal_to_words."""

from __future__ import annotations

import re

from prengine.text.morphology import analyze
from prengine.text.numbers import ordinal_to_words
from prengine.text.tokens import Token, lower_tr

_ROMAN_WORD = re.compile(r"^[IVX]+$", re.IGNORECASE)
_ORDINAL_HEADS = frozenset({"yüzyıl", "bölüm", "kısım", "cilt", "dönem"})


def _roman_int_ivx(s: str) -> int:
    s = s.upper()
    n = 0
    prev = 0
    for ch in reversed(s):
        val = {"I": 1, "V": 5, "X": 10}.get(ch, 0)
        if val < prev:
            n -= val
        else:
            n += val
        prev = val
    return n


def _title_upper(word: str) -> bool:
    if not word:
        return False
    return word[0] != lower_tr(word)[0]


def _ordinal_head(word: str) -> bool:
    w = lower_tr(word)
    if w in _ORDINAL_HEADS:
        return True
    parsed = analyze(w)
    return parsed is not None and parsed.root in _ORDINAL_HEADS


def _dot_then_word(tokens: list[Token], dot_index: int) -> int | None:
    j = dot_index + 1
    while j < len(tokens) and tokens[j].kind == "punct":
        if tokens[j].text in ",.?!…:;":
            return None
        j += 1
    if j < len(tokens) and tokens[j].kind == "word":
        return j
    return None


def try_read_roman(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "word" or not _ROMAN_WORD.fullmatch(tok.text):
        return None
    if index + 1 >= len(tokens):
        return None
    if tokens[index + 1].kind != "punct" or tokens[index + 1].text != ".":
        return None

    n = _roman_int_ivx(tok.text)
    if n <= 0:
        return None

    dot_idx = index + 1
    name_i = _dot_then_word(tokens, dot_idx)
    if name_i is not None:
        if _ordinal_head(tokens[name_i].text):
            spoken = f"{ordinal_to_words(n)} {tokens[name_i].text}"
            return spoken, {index, dot_idx, name_i}
        if _title_upper(tokens[name_i].text):
            spoken = f"{ordinal_to_words(n)} {tokens[name_i].text}"
            return spoken, {index, dot_idx, name_i}
        return None

    if len(tok.text) < 2:
        return None

    spoken = ordinal_to_words(n)
    return spoken, {index, dot_idx}