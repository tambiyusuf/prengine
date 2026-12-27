"""Türkçe ek listeleri; vurgu ve sözlük aynı kümeden yararlanır."""

from __future__ import annotations

from prengine.text.tokens import lower_tr

NEGATIVE_SUFFIXES: tuple[str, ...] = (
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

IYOR_SUFFIXES: tuple[str, ...] = (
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
)

ERINC_SUFFIXES: tuple[str, ...] = ("erek", "arak", "ince", "ınca", "unca", "ünce")

KEN_STEM_ENDINGS: tuple[str, ...] = (
    "ırmış",
    "irmiş",
    "urmuş",
    "ürmüş",
    "armış",
    "ermiş",
    "ır",
    "ir",
    "ur",
    "ür",
    "ar",
    "er",
    "miş",
    "mış",
    "muş",
    "müş",
    "yor",
    "acak",
    "ecek",
    "ıyor",
    "iyor",
    "uyor",
    "üyor",
)

PLAIN_PAST_SUFFIXES: frozenset[str] = frozenset(
    {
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
    }
)

COPULA_SUFFIXES: tuple[str, ...] = (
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
    *sorted(PLAIN_PAST_SUFFIXES, key=len, reverse=True),
)

COMPOSITE_COPULA_SUFFIXES: frozenset[str] = frozenset(
    {"mıştı", "mişti", "muştu", "müştü", "ecekti", "acaktı"}
)

SHORT_COPULA_SUFFIXES: frozenset[str] = frozenset(
    {"ydı", "ydi", "ydu", "ydü", "ymış", "ymiş", "ymuş", "ymüş", "ysa", "yse"}
)

PERSON_SUFFIXES: tuple[str, ...] = (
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

INSTRUMENTAL_SUFFIXES: tuple[str, ...] = ("yla", "yle", "la", "le")

AORIST_STEM_ENDINGS: tuple[str, ...] = ("ır", "ir", "ur", "ür", "ar", "er")

CAUSATIVE_STEM_ENDINGS: tuple[str, ...] = (
    "tır",
    "tir",
    "tur",
    "tür",
    "dır",
    "dir",
    "dur",
    "dür",
)

MIS_SUFFIX_ENDINGS: tuple[str, ...] = ("miş", "mış", "muş", "müş")


def strip_longest_suffix(word: str, suffixes: tuple[str, ...]) -> str | None:
    lw = lower_tr(word)
    for suf in sorted(suffixes, key=len, reverse=True):
        if lw.endswith(suf) and len(lw) > len(suf):
            return lw[: -len(suf)]
    return None