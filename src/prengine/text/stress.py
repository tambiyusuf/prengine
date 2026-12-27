"""Sözcük vurgusu; kurallar görev sırasıyla, ilk tutan geçerli."""

from __future__ import annotations

import csv
from importlib.resources import files
from typing import Callable

from prengine.text.lexicon import find_root
from prengine.text.stress_aorist import is_aorist_stem, vowel_count
from prengine.text.suffixes import (
    COMPOSITE_COPULA_SUFFIXES,
    COPULA_SUFFIXES,
    ERINC_SUFFIXES,
    INSTRUMENTAL_SUFFIXES,
    KEN_STEM_ENDINGS,
    MIS_SUFFIX_ENDINGS,
    NEGATIVE_SUFFIXES,
    PERSON_SUFFIXES,
    PLAIN_PAST_SUFFIXES,
    SHORT_COPULA_SUFFIXES,
    is_valid_suffix_chain,
)
from prengine.text.syllables import syllabify, syllable_open
from prengine.text.tokens import lower_tr

_VOWELS = frozenset("aeıioöuüâîû")
_STRESS_WORDS: dict[str, int] = {}
_PLACE_STRESS: dict[str, int | None] = {}
_PLACE_NAMES: tuple[str, ...] = ()
_NOMINAL_STEMS: frozenset[str] | None = None
_NOMINAL_SHAPE_SUFFIXES: tuple[str, ...] = (
    "lar",
    "ler",
    "lık",
    "lik",
    "luk",
    "lük",
    "sız",
    "siz",
    "suz",
    "süz",
)
_MANNER_SUFFIXES: tuple[str, ...] = ("ca", "ce", "ça", "çe")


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


def _load_nominal_stems() -> frozenset[str]:
    global _NOMINAL_STEMS
    if _NOMINAL_STEMS is not None:
        return _NOMINAL_STEMS
    path = files("prengine.text").joinpath("data/nominal_stems.tsv")
    with path.open(encoding="utf-8", newline="") as f:
        _NOMINAL_STEMS = frozenset(
            row["stem"].strip() for row in csv.DictReader(f, delimiter="\t")
        )
    return _NOMINAL_STEMS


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


def _is_nominal_stem(stem: str) -> bool:
    lw = lower_tr(stem)
    if find_root(stem) is not None:
        return True
    if lw in _load_nominal_stems():
        return True
    for suf in _NOMINAL_SHAPE_SUFFIXES:
        if lw.endswith(suf) and len(lw) > len(suf) + 1:
            return True
    return False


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


def _rule_exception(syls: list[str], word: str) -> tuple[int, str] | None:
    hit = find_root(word)
    if hit is None:
        return None
    _root, _rest, entry = hit
    if entry.stress is None:
        return None
    return entry.stress, "exception"


def _rule_place(syls: list[str], word: str) -> tuple[int, str] | None:
    parts = _place_stress_parts(word)
    if parts is None:
        return None
    head, _suffix = parts
    return _place_stress_index(head), "place"


def _rule_negative(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word)
    for suf in sorted(NEGATIVE_SUFFIXES, key=len, reverse=True):
        if not lw.endswith(suf) or len(lw) <= len(suf):
            continue
        stem = lw[: -len(suf)]
        if len(stem) < 2:
            continue
        if suf[0] == "m" and len(stem) < 3:
            continue
        if suf.endswith("yor") and suf[0] == "m" and len(stem) < 3:
            continue
        if suf.endswith("yor") and suf[0] == "m" and stem[-1] == "m":
            continue
        syls_stem = syllabify(stem)
        if syls_stem:
            return len(syls_stem) - 1, "negative"
    return None


def _stress_suffix_first_vowel(word: str, suffix: str) -> int | None:
    lw = lower_tr(word)
    if not lw.endswith(suffix) or len(lw) <= len(suffix):
        return None
    start = len(lw) - len(suffix)
    pos = 0
    for i, syl in enumerate(syllabify(lw)):
        end = pos + len(syl)
        if pos <= start < end:
            return i
        if start < pos:
            return i
        pos = end
    return None


def _stress_at_offset(word: str, suffix_start: int) -> int | None:
    syls = _syllables(word)
    pos = 0
    lw = lower_tr(word)
    for i, syl in enumerate(syls):
        for j in range(len(syl)):
            abs_pos = pos + j
            if abs_pos >= suffix_start and lw[abs_pos] in _VOWELS:
                return i
        pos += len(syl)
    return None


def _rule_iyor(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word).replace("'", "")
    parts = syllabify(lw)
    for i, syl in enumerate(parts):
        if syl != "yor":
            continue
        if i == 0:
            continue
        prev = parts[i - 1]
        if not prev or prev[-1] not in "iıuü":
            continue
        return i - 1, "iyor"
    return None


def _rule_manner_ca(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word).replace("'", "")
    for suf in sorted(_MANNER_SUFFIXES, key=len, reverse=True):
        if not lw.endswith(suf) or len(lw) <= len(suf) + 1:
            continue
        if not is_valid_suffix_chain(suf):
            continue
        stem = lw[: -len(suf)]
        if not _is_nominal_stem(stem):
            continue
        stem_syls = syllabify(stem)
        if not stem_syls:
            continue
        idx = _stress_with_rule(stem)[0]
        if idx >= len(stem_syls):
            idx = len(stem_syls) - 1
        return idx, "manner_ca"
    return None


def _rule_erinc(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word)
    for suf in sorted(ERINC_SUFFIXES, key=len, reverse=True):
        if not lw.endswith(suf) or len(lw) <= len(suf):
            continue
        stem = lw[: -len(suf)]
        if vowel_count(stem) < 1:
            continue
        if suf in ("erek", "arak") and len(syllabify(stem)) < 2:
            continue
        hit = _stress_suffix_first_vowel(word, suf)
        if hit is not None:
            return hit, "erinc"
    return None


def _rule_ken(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word)
    if not lw.endswith("ken") or len(lw) <= 3:
        return None
    stem = lw[:-3]
    if vowel_count(stem) < 2:
        return None
    for end in KEN_STEM_ENDINGS:
        if stem.endswith(end):
            stem_syls = syllabify(stem)
            if stem_syls:
                return len(stem_syls) - 1, "ken"
    return None


def _copula_stem(lw: str, suf: str) -> str | None:
    if suf in PLAIN_PAST_SUFFIXES:
        stem = lw[: -len(suf)]
        if is_aorist_stem(stem) and vowel_count(stem) >= 2:
            return stem
        return None
    if suf in COMPOSITE_COPULA_SUFFIXES:
        stem = lw[:-2]
        return stem if vowel_count(stem) >= 2 else None
    stem = lw[: -len(suf)]
    if suf in SHORT_COPULA_SUFFIXES and vowel_count(stem) < 2:
        return None
    return stem


def _rule_copula(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word)
    for suf in sorted(COPULA_SUFFIXES, key=len, reverse=True):
        if not lw.endswith(suf) or len(lw) <= len(suf):
            continue
        stem = _copula_stem(lw, suf)
        if stem is None:
            continue
        stem_syls = syllabify(stem)
        if not stem_syls:
            continue
        if _is_nominal_stem(stem):
            return _stress_with_rule(stem)[0], "copula"
        return len(stem_syls) - 1, "copula"
    return None


def _stem_before_person_suffix(stem: str) -> bool:
    if stem.endswith(("ecek", "acak", "eceğ", "acağ")):
        return True
    return stem.endswith(MIS_SUFFIX_ENDINGS)


def _rule_person(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word)
    for ps in PERSON_SUFFIXES:
        if not lw.endswith(ps) or len(lw) <= len(ps):
            continue
        stem = lw[: -len(ps)]
        if not stem:
            continue
        if _stem_before_person_suffix(stem):
            stem_syls = syllabify(stem)
            if stem.endswith(("ecek", "acak", "eceğ", "acağ")) and len(stem_syls) >= 2:
                return len(stem_syls) - 1, "person"
            return len(stem_syls) - 1, "person"
        if is_aorist_stem(stem) and vowel_count(stem) >= 2:
            stem_syls = syllabify(stem)
            return len(stem_syls) - 1, "person"
    return None


def _la_stem_ok(stem: str) -> bool:
    syls = syllabify(stem)
    if len(syls) < 2:
        return False
    last = stem[-1]
    if last in _VOWELS:
        return False
    return last not in "l"


def _rule_plain_past(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word)
    for suf in sorted(PLAIN_PAST_SUFFIXES, key=len, reverse=True):
        if not lw.endswith(suf) or len(lw) <= len(suf):
            continue
        stem = lw[: -len(suf)]
        if len(stem) < 2:
            continue
        if is_aorist_stem(stem) and vowel_count(stem) >= 2:
            continue
        if _is_nominal_stem(stem):
            return _stress_with_rule(stem)[0], "plain_past_nominal"
        return len(syls) - 1, "plain_past_verb"
    return None


def _rule_instrumental(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word)
    for suf in INSTRUMENTAL_SUFFIXES:
        if not lw.endswith(suf) or len(lw) <= len(suf):
            continue
        stem = lw[: -len(suf)]
        stem_syls = syllabify(stem)
        if len(stem_syls) < 2:
            continue
        if suf in ("yla", "yle") or _la_stem_ok(stem):
            return len(stem_syls) - 1, "instrumental"
    return None


def _rule_final(syls: list[str], word: str) -> tuple[int, str]:
    return len(syls) - 1 if syls else 0, "final"


_RULES: tuple[Callable[[list[str], str], tuple[int, str] | None], ...] = (
    _rule_stress_words,
    _rule_exception,
    _rule_place,
    _rule_negative,
    _rule_iyor,
    _rule_manner_ca,
    _rule_erinc,
    _rule_ken,
    _rule_copula,
    _rule_person,
    _rule_instrumental,
    _rule_plain_past,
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