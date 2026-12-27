"""İstisna kök sözlüğü ve kök–ek ayrımı."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from importlib.resources import files

from prengine.text.suffixes import (
    LEXICON_SUFFIXES,
    THIRD_POSSESSIVE_SUFFIXES,
    is_valid_suffix_chain,
)
from prengine.text.tokens import lower_tr

_VOWELS = frozenset("aeıioöuüâîû")
_SOFTEN = {"p": "b", "ç": "c", "t": "d", "k": "ğ"}

_ENTRIES: list[tuple[str, "LexEntry"]] | None = None
_SPELLING: list[tuple[str, str]] | None = None


@dataclass(frozen=True)
class LexEntry:
    stress: int | None
    long_syllables: frozenset[int]
    lengthen: bool
    note: str


def _parse_long(raw: str) -> frozenset[int]:
    raw = raw.strip()
    if not raw:
        return frozenset()
    return frozenset(int(part.strip()) - 1 for part in raw.split(",") if part.strip())


def _load() -> list[tuple[str, LexEntry]]:
    global _ENTRIES
    if _ENTRIES is not None:
        return _ENTRIES
    path = files("prengine.text").joinpath("data/exceptions.tsv")
    rows: list[tuple[str, LexEntry]] = []
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            root = row["root"].strip()
            sraw = row["stress"].strip()
            stress = int(sraw) - 1 if sraw else None
            lengthen = row["lengthen"].strip() == "1"
            entry = LexEntry(
                stress=stress,
                long_syllables=_parse_long(row["long"]),
                lengthen=lengthen,
                note=row.get("note", "").strip(),
            )
            rows.append((root, entry))
    rows.sort(key=lambda x: len(x[0]), reverse=True)
    _ENTRIES = rows
    return _ENTRIES


def _load_spelling() -> list[tuple[str, str]]:
    global _SPELLING
    if _SPELLING is not None:
        return _SPELLING
    path = files("prengine.text").joinpath("data/spelling.tsv")
    rows: list[tuple[str, str]] = []
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            plain = row["plain"].strip()
            rooted = row["root"].strip()
            rows.append((plain, rooted))
    rows.sort(key=lambda x: len(x[0]), reverse=True)
    _SPELLING = rows
    return _SPELLING


def apply_spelling(word: str) -> str:
    if not word:
        return word
    if "'" in word:
        head, sep, tail = word.partition("'")
        return apply_spelling(head) + sep + tail
    lw = lower_tr(word)
    for plain, rooted in _load_spelling():
        for prefix in _root_prefixes(plain):
            if not lw.startswith(prefix):
                continue
            rest = lw[len(prefix) :]
            if rest and not is_valid_suffix_chain(rest):
                continue
            return rooted + word[len(prefix) :]
    return word


def _first_lexicon_suffix(rest: str) -> str | None:
    lw = lower_tr(rest)
    for suf in sorted(LEXICON_SUFFIXES, key=len, reverse=True):
        if lw == suf:
            return suf
        if lw.startswith(suf) and len(lw) > len(suf):
            return suf
    return None


def _rest_ok_for_root(prefix: str, rest: str) -> bool:
    if not is_valid_suffix_chain(rest):
        return False
    first = _first_lexicon_suffix(rest)
    if first not in THIRD_POSSESSIVE_SUFFIXES:
        return True
    return lower_tr(prefix)[-1] in _VOWELS


def _root_prefixes(root: str) -> list[str]:
    lw = lower_tr(root)
    forms = {lw}
    last = lw[-1]
    if last in _SOFTEN:
        forms.add(lw[:-1] + _SOFTEN[last])
        if last == "k":
            forms.add(lw[:-1] + "g")
    return sorted(forms, key=len, reverse=True)


def find_root(word: str) -> tuple[str, str, LexEntry] | None:
    lw = lower_tr(apply_spelling(word)).replace("'", "")
    for root, entry in _load():
        for prefix in _root_prefixes(root):
            if not lw.startswith(prefix):
                continue
            rest = lw[len(prefix) :]
            if rest and not _rest_ok_for_root(prefix, rest):
                continue
            return root, rest, entry
    return None