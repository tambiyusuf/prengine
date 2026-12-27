"""Sözcük vurgusu; kurallar görev sırasıyla, ilk tutan geçerli."""

from __future__ import annotations

import csv
from importlib.resources import files
from typing import Callable

from prengine.text.syllables import syllabify, syllable_open
from prengine.text.tokens import lower_tr

_VOWELS = frozenset("aeıioöuüâîû")
_STRESS_WORDS: dict[str, int] = {}
_PLACE_STRESS: dict[str, int | None] = {}


def _load_tsv() -> None:
    if _STRESS_WORDS:
        return
    root = files("prengine.text").joinpath("data")
    with (root / "stress_words.tsv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            w = row["word"].strip()
            _STRESS_WORDS[lower_tr(w)] = int(row["stress"]) - 1
    with (root / "places.tsv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            name = row["name"].strip()
            raw = row["stress"].strip()
            val = int(raw) - 1 if raw else None
            _PLACE_STRESS[name] = val
            _PLACE_STRESS[lower_tr(name)] = val


def _vowel_positions(word: str) -> list[int]:
    return [i for i, ch in enumerate(word) if ch in _VOWELS]


def _vowel_count(word: str) -> int:
    return sum(1 for ch in word if ch in _VOWELS)


def _starts_upper(word: str) -> bool:
    if not word:
        return False
    return word[0] != lower_tr(word)[0]


def _syllables(word: str) -> list[str]:
    return syllabify(lower_tr(word).replace("'", ""))


def _from_end_index(n_syl: int, sondan: int) -> int:
    return n_syl - sondan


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
    if not _starts_upper(word):
        return None
    _load_tsv()
    head = word.split("'")[0]
    if head not in _PLACE_STRESS and lower_tr(head) not in _PLACE_STRESS:
        return None
    if head in _PLACE_STRESS:
        fixed = _PLACE_STRESS[head]
    else:
        fixed = _PLACE_STRESS[lower_tr(head)]
    n = len(syls)
    if n == 0:
        return 0, "place"
    if fixed is not None:
        return fixed, "place"
    w = lower_tr(head)
    if w.endswith("iye") and n >= 3:
        return n - 3, "place_iye"
    if w.endswith("istan"):
        return n - 1, "place_istan"
    return _sezer(syls), "place_sezer"


def _strip_suffix(word: str, suffixes: tuple[str, ...]) -> str | None:
    lw = lower_tr(word)
    for suf in sorted(suffixes, key=len, reverse=True):
        if lw.endswith(suf) and len(lw) > len(suf):
            return lw[: -len(suf)]
    return None


def _stress_before_suffix(word: str, suffixes: tuple[str, ...]) -> int | None:
    stem = _strip_suffix(word, suffixes)
    if stem is None or len(stem) < 2:
        return None
    syls = syllabify(stem)
    if not syls:
        return None
    return len(syls) - 1


_NEG_SUFFIXES = (
    "miyordum",
    "muyordum",
    "mıyordum",
    "müyordum",
    "miyordun",
    "muyordun",
    "mıyordun",
    "müyordun",
    "miyorduk",
    "muyorduk",
    "mıyorduk",
    "müyorduk",
    "miyordu",
    "muyordu",
    "mıyordu",
    "müyordu",
    "miyorum",
    "muyorum",
    "mıyorum",
    "müyorum",
    "miyorsun",
    "muyorsun",
    "mıyorsun",
    "müyorsun",
    "miyoruz",
    "muyoruz",
    "mıyoruz",
    "müyoruz",
    "miyorsunuz",
    "muyorsunuz",
    "mıyorsunuz",
    "müyorsunuz",
    "miyor",
    "muyor",
    "mıyor",
    "müyor",
    "meyeceğim",
    "mayacağım",
    "meyeceksin",
    "mayacaksın",
    "meyeceğiz",
    "mayacağız",
    "meyeceksiniz",
    "mayacaksınız",
    "meyecek",
    "mayacak",
    "memişim",
    "mamışım",
    "memişsin",
    "mamışsın",
    "memişiz",
    "mamışız",
    "memişsiniz",
    "mamışsınız",
    "memiş",
    "mamış",
    "medim",
    "madım",
    "medin",
    "madın",
    "medi",
    "madı",
    "medik",
    "madık",
    "mediniz",
    "madınız",
    "mesin",
    "masın",
    "meden",
    "madan",
)


def _rule_negative(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word)
    for suf in sorted(_NEG_SUFFIXES, key=len, reverse=True):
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


def _match_iyor(word: str) -> int | None:
    lw = lower_tr(word)
    for suf in (
        "iyordum",
        "iyordun",
        "iyorduk",
        "iyordunuz",
        "iyordu",
        "iyorum",
        "iyorsun",
        "iyoruz",
        "iyorsunuz",
        "iyor",
        "ıyordu",
        "uyordu",
        "üyordu",
        "ıyor",
        "uyor",
        "üyor",
    ):
        if not lw.endswith(suf):
            continue
        if _vowel_count(lw[: -len(suf)]) < 1:
            continue
        return _stress_suffix_first_vowel(word, suf)
    return None


def _rule_iyor(syls: list[str], word: str) -> tuple[int, str] | None:
    idx = _match_iyor(word)
    if idx is None:
        return None
    return idx, "iyor"


_INCE_SUFFIXES = ("erek", "arak", "ince", "ınca", "unca", "ünce")


def _rule_erinc(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word)
    for suf in sorted(_INCE_SUFFIXES, key=len, reverse=True):
        if not lw.endswith(suf) or len(lw) <= len(suf):
            continue
        stem = lw[: -len(suf)]
        if _vowel_count(stem) < 1:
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
    if _vowel_count(stem) < 2:
        return None
    for end in ("ırmış", "irmiş", "urmuş", "ürmüş", "armış", "ermiş",
                "ır", "ir", "ur", "ür", "ar", "er", "miş", "mış", "muş", "müş",
                "yor", "acak", "ecek", "ıyor", "iyor", "uyor", "üyor"):
        if stem.endswith(end):
            stem_syls = syllabify(stem)
            if stem_syls:
                return len(stem_syls) - 1, "ken"
    return None


_COPULA_SUFFIXES = (
    "mıştık",
    "miştik",
    "muştuk",
    "müştük",
    "mıştınız",
    "miştiniz",
    "mıştı",
    "mişti",
    "muştı",
    "müştü",
    "ecektik",
    "acaktık",
    "ecektiniz",
    "acaktınız",
    "ecekti",
    "acaktı",
    "ırdı",
    "irdi",
    "urdu",
    "ürdü",
    "ardı",
    "erdi",
    "ydık",
    "ydik",
    "yduk",
    "ydük",
    "ydınız",
    "ydiniz",
    "ydunuz",
    "ydünüz",
    "ydı",
    "ydi",
    "ydu",
    "ydü",
    "ymış",
    "ymiş",
    "ymuş",
    "ymüş",
    "ysa",
    "yse",
    "dık",
    "dik",
    "duk",
    "dük",
    "dınız",
    "diniz",
    "dunuz",
    "dünüz",
    "dı",
    "di",
    "du",
    "dü",
    "tı",
    "ti",
    "tu",
    "tü",
)


def _rule_copula(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word)
    for suf in sorted(_COPULA_SUFFIXES, key=len, reverse=True):
        if not lw.endswith(suf) or len(lw) <= len(suf):
            continue
        stem = lw[: -len(suf)]
        short = suf in ("ydı", "ydi", "ydu", "ydü", "ymış", "ymiş", "ymuş", "ymüş", "ysa", "yse")
        plain = suf in ("dı", "di", "du", "dü", "tı", "ti", "tu", "tü")
        if short and _vowel_count(stem) < 2:
            continue
        if plain and len(stem) < 3:
            continue
        if plain and stem[-1] == "m":
            continue
        stem_syls = syllabify(stem)
        if stem_syls:
            return len(stem_syls) - 1, "copula"
    return None


_PERSON_SUFFIXES = (
    "siniz",
    "sınız",
    "sunuz",
    "sünüz",
    "sin",
    "sın",
    "sun",
    "sün",
    "im",
    "ım",
    "um",
    "üm",
    "iz",
    "ız",
    "uz",
    "üz",
)


def _rule_person(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word)
    for ps in _PERSON_SUFFIXES:
        if not lw.endswith(ps) or len(lw) <= len(ps):
            continue
        stem = lw[: -len(ps)]
        if not stem:
            continue
        if stem.endswith(("ecek", "acak", "miş", "mış", "muş", "müş")):
            stem_syls = syllabify(stem)
            return len(stem_syls) - 1, "person"
        if len(stem) >= 2 and stem[-1] == "r" and stem[-2] in _VOWELS:
            stem_syls = syllabify(stem)
            return len(stem_syls) - 1, "person"
        if len(stem) >= 3 and stem[-1] in "aeıioöuü" and stem[-2] == "r":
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
    # "mahalle" ile bitiyorsa gövde zaten l ile biter, ek değil
    return last not in "l"


def _rule_instrumental(syls: list[str], word: str) -> tuple[int, str] | None:
    lw = lower_tr(word)
    for suf in ("yla", "yle", "la", "le"):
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
    _rule_place,
    _rule_negative,
    _rule_iyor,
    _rule_erinc,
    _rule_ken,
    _rule_copula,
    _rule_person,
    _rule_instrumental,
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
    return "".join(parts)