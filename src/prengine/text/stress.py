"""Sözcük vurgusu; kurallar görev sırasıyla, ilk tutan geçerli."""

from __future__ import annotations

import csv
from importlib.resources import files
from typing import Callable

from prengine.text.morphology import analyze
from prengine.text.morphology_stress import morphology_stress_index
from prengine.text.syllables import syllabify, syllable_open
from prengine.text.tokens import lower_tr

_VOWELS = frozenset("aeıioöuüâîû")
_STRESS_WORDS: dict[str, int] = {}
_PLACE_STRESS: dict[str, int | None] = {}
_PLACE_NAMES: tuple[str, ...] = ()
def _load_tsv() -> None:
    global _PLACE_NAMES
    if _STRESS_WORDS:
        return
    root = files("prengine.text").joinpath("data")
    with (root / "stress_words.tsv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            w = row["word"].strip()
            _STRESS_WORDS[lower_tr(w)] = int(row["stress"]) - 1
    names: list[str] = []
    with (root / "places.tsv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            name = row["name"].strip()
            raw = row["stress"].strip()
            val = int(raw) - 1 if raw else None
            _PLACE_STRESS[name] = val
            _PLACE_STRESS[lower_tr(name)] = val
            names.append(name)
    _PLACE_NAMES = tuple(sorted(set(names), key=len, reverse=True))


def _place_in_lexicon(name: str) -> bool:
    _load_tsv()
    return name in _PLACE_STRESS or lower_tr(name) in _PLACE_STRESS


def _place_stress_parts(word: str) -> tuple[str, str] | None:
    if not _starts_upper(word):
        return None
    _load_tsv()
    if "'" in word:
        head, _, tail = word.partition("'")
        if _place_in_lexicon(head):
            return head, "'" + tail
        return None
    lw = lower_tr(word)
    for pname in _PLACE_NAMES:
        plw = lower_tr(pname)
        if not lw.startswith(plw) or len(lw) <= len(plw):
            continue
        head = word[: len(plw)]
        rest = word[len(plw) :]
        if lower_tr(rest).startswith(("lı", "li", "lu", "lü")):
            return head, rest
    if _place_in_lexicon(word):
        return word, ""
    return None


def _place_stress_index(head: str) -> int:
    head_syls = syllabify(head)
    n = len(head_syls)
    if n == 0:
        return 0
    if head in _PLACE_STRESS:
        fixed = _PLACE_STRESS[head]
    else:
        fixed = _PLACE_STRESS[lower_tr(head)]
    if fixed is not None:
        return fixed
    w = lower_tr(head)
    if w.endswith("iye") and n >= 3:
        return n - 3
    if w.endswith("istan"):
        return n - 1
    return _sezer(head_syls)


def _starts_upper(word: str) -> bool:
    if not word:
        return False
    return word[0] != lower_tr(word)[0]


def _syllables(word: str) -> list[str]:
    parts = _place_stress_parts(word)
    if parts:
        return syllabify(parts[0])
    return syllabify(lower_tr(word).replace("'", ""))


def _sezer(syls: list[str]) -> int:
    n = len(syls)
    if n <= 1:
        return 0
    if n == 2:
        return 0
    third = syls[-3]
    second = syls[-2]
    if not syllable_open(third) and syllable_open(second):
        return n - 3
    return n - 2


def _rule_stress_words(syls: list[str], word: str) -> tuple[int, str] | None:
    _load_tsv()
    key = lower_tr(word)
    hit = _STRESS_WORDS.get(key)
    if hit is None:
        return None
    return hit, "stress_words"


def _rule_place(syls: list[str], word: str) -> tuple[int, str] | None:
    parts = _place_stress_parts(word)
    if parts is None:
        return None
    head, _suffix = parts
    return _place_stress_index(head), "place"


def _syl_index_at(syls: list[str], abs_pos: int, lw: str) -> int:
    pos = 0
    for i, syl in enumerate(syls):
        end = pos + len(syl)
        if pos <= abs_pos < end:
            return i
        pos = end
    return max(len(syls) - 1, 0)


def _rule_verbal_iyor(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word).replace("'", "")
    for suf in ("iyordu", "uyordu", "ıyordu", "üyordu"):
        if lw.endswith(suf):
            pos = len(lw) - len(suf)
            return _syl_index_at(syls, pos, lw), "verbal_iyor"
    for suf in ("uyor", "üyor", "ıyor", "iyor", "yor"):
        if not lw.endswith(suf):
            continue
        pos = len(lw) - len(suf)
        return _syl_index_at(syls, pos, lw), "verbal_iyor"
    return None


def _rule_morphology(syls: list[str], word: str) -> tuple[int, str] | None:
    analysis = analyze(word)
    if analysis is None:
        return _rule_verbal_iyor(syls, word)
    return morphology_stress_index(word, analysis), "morphology"


def _rule_final(syls: list[str], word: str) -> tuple[int, str]:
    return len(syls) - 1 if syls else 0, "final"


_RULES: tuple[Callable[[list[str], str], tuple[int, str] | None], ...] = (
    _rule_stress_words,
    _rule_place,
    _rule_morphology,
    _rule_final,
)


def _stress_with_rule(word: str) -> tuple[int, str]:
    syls = _syllables(word)
    if not syls:
        return 0, "final"
    for rule in _RULES:
        hit = rule(syls, word)
        if hit is not None:
            return hit
    return _rule_final(syls, word)


def stressed_syllable(word: str) -> int:
    return _stress_with_rule(word)[0]


def add_stress(word: str) -> str:
    place = _place_stress_parts(word)
    if place:
        head, suffix = place
        syls = syllabify(head)
    else:
        suffix = ""
        syls = syllabify(lower_tr(word).replace("'", ""))
    if not syls:
        return word
    idx = stressed_syllable(word)
    parts: list[str] = []
    for i, syl in enumerate(syls):
        if i == idx:
            parts.append("ˈ" + syl)
        else:
            parts.append(syl)
    return "".join(parts) + suffix