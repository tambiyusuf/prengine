"""Uzun metni ses modeline verilecek parçalara böler."""

from __future__ import annotations

import re

from prengine.text.abbrev_read import _load_expansions
from prengine.text.tokens import prepare_text

_SENTENCE_END = re.compile(r"[.!?…]+[\"”»')\]]*(?=\s)")
_CLAUSE_END = re.compile(r"(?:[;:,]|\s[–—-])(?=\s)")


def _ends_sentence(text: str, dot: int, end: int) -> bool:
    """Nokta cümleyi mi bitiriyor, yoksa kısaltma ya da sıra sayısı mı?"""
    if text[dot] != "." or text[dot : dot + 2] == "..":
        return True
    before = text[:dot].split()
    word = before[-1].lstrip("\"“«'([") if before else ""
    following = text[end:].lstrip()[:1]
    if following and following.islower():
        return False
    if f"{word}." in _abbreviations():
        return False
    # M. Kemal, 5. Cadde, IV. Murat
    if len(word) == 1 and word.isupper():
        return False
    return not (word.isdigit() and len(word) <= 2) and not re.fullmatch(r"[IVX]+", word)


def _abbreviations() -> frozenset[str]:
    return frozenset(part for key in _load_expansions() for part in key.split())


def _cut(text: str, ends: list[int]) -> list[str]:
    parts = [text[a:b].strip() for a, b in zip([0, *ends], [*ends, len(text)])]
    return [p for p in parts if p]


def _pack(parts: list[str], limit: int) -> list[str]:
    out: list[str] = []
    for part in parts:
        if out and len(out[-1]) + 1 + len(part) <= limit:
            out[-1] += " " + part
        else:
            out.append(part)
    return out


def _sentences(text: str) -> list[str]:
    ends = [
        m.end()
        for m in _SENTENCE_END.finditer(text)
        if _ends_sentence(text, m.start(), m.end())
    ]
    return _cut(text, ends)


def _split_long(sentence: str, limit: int) -> list[str]:
    if len(sentence) <= limit:
        return [sentence]
    clauses = _cut(sentence, [m.end() for m in _CLAUSE_END.finditer(sentence)])
    out: list[str] = []
    for clause in clauses:
        if len(clause) <= limit:
            out.append(clause)
            continue
        words: list[str] = []
        for word in clause.split():
            words += [word[i : i + limit] for i in range(0, len(word), limit)]
        out += _pack(words, limit)
    return _pack(out, limit)


def chunk_text(text: str, max_chars: int = 250) -> list[str]:
    """Metni en çok max_chars uzunluğunda parçalara böler.

    Önce paragraf, sonra cümle, sığmazsa virgül, en son boşluk sınırı kullanılır.
    """
    from prengine.text.errors import chunk_max_chars_error, require_text

    text = require_text(text, what="chunk_text")
    if max_chars < 1:
        raise chunk_max_chars_error(max_chars)
    out: list[str] = []
    for paragraph in re.split(r"\n\s*\n", prepare_text(text)):
        paragraph = " ".join(paragraph.split())
        pieces = [p for s in _sentences(paragraph) for p in _split_long(s, max_chars)]
        out += _pack(pieces, max_chars)
    return out
