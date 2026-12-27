"""Roma rakamı; yalnızca ardından büyük harfli ad gelince."""

from __future__ import annotations

import re

from prengine.text.numbers import _ordinal_words
from prengine.text.tokens import Token, lower_tr

_ROMAN_WORD = re.compile(r"^[IVXLCDM]+$", re.IGNORECASE)

_VALUES = (
    ("M", 1000),
    ("CM", 900),
    ("D", 500),
    ("CD", 400),
    ("C", 100),
    ("XC", 90),
    ("L", 50),
    ("XL", 40),
    ("X", 10),
    ("IX", 9),
    ("V", 5),
    ("IV", 4),
    ("I", 1),
)


def _roman_int(s: str) -> int:
    s = s.upper()
    n = 0
    for sym, val in _VALUES:
        while s.startswith(sym):
            n += val
            s = s[len(sym) :]
    return n


def _title_upper(word: str) -> bool:
    if not word:
        return False
    return word[0] != lower_tr(word)[0]


def try_read_roman(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "word" or not _ROMAN_WORD.fullmatch(tok.text):
        return None
    if index + 2 >= len(tokens):
        return None
    if tokens[index + 1].kind != "punct" or tokens[index + 1].text != ".":
        return None
    name_tok = tokens[index + 2]
    if name_tok.kind != "word" or not _title_upper(name_tok.text):
        return None
    n = _roman_int(tok.text)
    if n <= 0:
        return None
    spoken = f"{_ordinal_words(n)} {name_tok.text}"
    return spoken, {index, index + 1, index + 2}