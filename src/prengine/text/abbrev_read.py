"""Kısaltma açılımı ve harf adları."""

from __future__ import annotations

import csv
import re
from importlib.resources import files

from prengine.text.syllables import syllabify
from prengine.text.tokens import Token, lower_tr

_EXPANSIONS: dict[str, str] | None = None
_READINGS: dict[str, str] | None = None
_PLACE_NAMES_LOWER: frozenset[str] | None = None

_LETTER_NAMES: dict[str, str] = {
    "b": "be",
    "c": "ce",
    "ç": "çe",
    "d": "de",
    "f": "fe",
    "g": "ge",
    "h": "he",
    "j": "je",
    "k": "ke",
    "l": "le",
    "m": "me",
    "n": "ne",
    "p": "pe",
    "r": "re",
    "s": "se",
    "ş": "şe",
    "t": "te",
    "v": "ve",
    "y": "ye",
    "z": "ze",
}
_VOWEL_READINGS = {
    "A": "a",
    "E": "e",
    "I": "ı",
    "İ": "i",
    "O": "o",
    "Ö": "ö",
    "U": "u",
    "Ü": "ü",
}
_TR_CONSONANT_PAIRS = frozenset(
    {
        "lb",
        "lc",
        "lp",
        "lt",
        "rb",
        "rc",
        "rd",
        "rf",
        "rg",
        "rk",
        "rl",
        "rm",
        "rn",
        "rp",
        "rs",
        "rt",
        "rv",
        "rz",
        "mb",
        "mp",
        "nt",
        "nd",
        "nk",
        "ns",
        "st",
        "sp",
        "sk",
        "tr",
        "kr",
        "pr",
        "gr",
        "fr",
        "br",
        "dr",
        "kl",
        "pl",
        "bl",
        "çk",
        "şk",
        "lm",
        "nk",
    }
)
_VOWELS = frozenset("aeıioöuüAEIİOÖUÜ")
_VOWEL_STR = "aeıioöüAEIİOÖUÜ"


def _load_expansions() -> dict[str, str]:
    global _EXPANSIONS
    if _EXPANSIONS is not None:
        return _EXPANSIONS
    path = files("prengine.text").joinpath("data/abbrev_expansions.tsv")
    out: dict[str, str] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            out[row["abbrev"].strip()] = row["expansion"].strip()
    _EXPANSIONS = out
    return _EXPANSIONS


def _load_place_names_lower() -> frozenset[str]:
    global _PLACE_NAMES_LOWER
    if _PLACE_NAMES_LOWER is not None:
        return _PLACE_NAMES_LOWER
    path = files("prengine.text").joinpath("data/places.tsv")
    out: set[str] = set()
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            out.add(lower_tr(row["name"].strip()))
    _PLACE_NAMES_LOWER = frozenset(out)
    return _PLACE_NAMES_LOWER


def _has_vowel(word: str) -> bool:
    return any(ch in _VOWELS for ch in word if ch.isalpha())


def _preserve_as_word(word: str) -> bool:
    if not _word_all_upper(word):
        return False
    lw = lower_tr(word)
    if lw in _load_place_names_lower():
        return True
    alpha = [ch for ch in word if ch.isalpha()]
    return len(alpha) >= 6 and _has_vowel(word)


def _load_readings() -> dict[str, str]:
    global _READINGS
    if _READINGS is not None:
        return _READINGS
    path = files("prengine.text").joinpath("data/abbrev_readings.tsv")
    out: dict[str, str] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            out[row["abbrev"].strip()] = row["reading"].strip()
    _READINGS = out
    return _READINGS


def _is_upper_letter(ch: str) -> bool:
    lw = lower_tr(ch)
    return ch != lw and ch.isalpha()


def _word_all_upper(word: str) -> bool:
    letters = [ch for ch in word if ch.isalpha()]
    if not letters:
        return False
    return all(_is_upper_letter(ch) for ch in letters)


def _sentence_all_upper(tokens: list[Token]) -> bool:
    words = [t.text for t in tokens if t.kind == "word"]
    if len(words) < 2:
        return False
    return all(_word_all_upper(w) for w in words)


def _mixed_case_text(tokens: list[Token]) -> bool:
    words = [t.text for t in tokens if t.kind == "word"]
    if len(words) < 2:
        return False
    has_upper = any(_word_all_upper(w) for w in words)
    has_lower = any(
        any(ch.isalpha() and not _is_upper_letter(ch) for ch in w) for w in words
    )
    return has_upper and has_lower


def _word_like_acronym(word: str) -> bool:
    if len(word) < 3 or not _word_all_upper(word):
        return False
    lw = lower_tr(word)
    if lw.endswith("kara") and len(lw) >= 6:
        return False
    if lw.endswith("parta") and len(lw) >= 6:
        return False
    syls = syllabify(lw)
    for syl in syls:
        if not any(c in _VOWELS for c in syl):
            return False
        onset = "".join(c for c in syl if c not in _VOWELS)
        if len(onset) > 2:
            return False
        if len(onset) == 2 and onset not in _TR_CONSONANT_PAIRS:
            return False
    if len(lw) >= 2:
        pair = lw[-2:]
        if (
            pair[0] not in _VOWELS
            and pair[1] not in _VOWELS
            and pair not in _TR_CONSONANT_PAIRS
        ):
            return False
    return True


def _letter_by_letter(word: str) -> str:
    parts: list[str] = []
    for ch in word:
        if ch in _VOWEL_READINGS:
            parts.append(_VOWEL_READINGS[ch])
            continue
        key = lower_tr(ch)
        if key in _LETTER_NAMES:
            parts.append(_LETTER_NAMES[key])
            continue
        parts.append(ch)
    return " ".join(parts)


def _vowelless(word: str) -> bool:
    letters = [ch for ch in word if ch.isalpha()]
    return bool(letters) and not any(ch in _VOWELS for ch in letters)


def expand_abbrev_word(
    word: str,
    *,
    sentence_all_upper: bool,
    has_following_dot: bool,
    mixed_case: bool = False,
) -> str | None:
    if len(word) == 1 and _is_upper_letter(word):
        return None

    if "'" in word:
        head, _, tail = word.partition("'")
        if _preserve_as_word(head):
            return None
        if (
            _word_all_upper(head)
            and len(head) >= 3
            and _word_like_acronym(head)
        ):
            return word
        inner = expand_abbrev_word(
            head,
            sentence_all_upper=sentence_all_upper,
            has_following_dot=False,
            mixed_case=mixed_case,
        )
        if inner is None and _word_all_upper(head) and len(head) >= 2:
            if _vowelless(head) or not (
                len(head) >= 3 and _word_like_acronym(head)
            ):
                inner = _letter_by_letter(head)
        if inner is None:
            return None
        if _word_all_upper(head) and inner == _letter_by_letter(head):
            return f"{inner} {tail}" if tail else inner
        return inner + tail

    expansions = _load_expansions()
    if has_following_dot:
        key = f"{word}."
        if key in expansions:
            return expansions[key]

    readings = _load_readings()
    if word in readings:
        tail = ""
        if "'" in word:
            head, _, suf = word.partition("'")
            spoken = readings.get(head, readings.get(word, ""))
            if spoken:
                return spoken + suf
        return readings[word]

    if not _word_all_upper(word) or len(word) < 2:
        return None

    if _preserve_as_word(word):
        return None

    if sentence_all_upper or mixed_case:
        if sentence_all_upper:
            return None
        if _vowelless(word) and len(word) >= 3:
            return _letter_by_letter(word)
        return None

    if has_following_dot and re.fullmatch(r"[IVX]+", word, re.IGNORECASE):
        return None

    if _vowelless(word):
        return _letter_by_letter(word)

    if len(word) >= 3 and _word_like_acronym(word):
        return word

    if not _word_all_upper(word):
        return None

    if 2 <= len(word) <= 4:
        return _letter_by_letter(word)
    return None


def expand_abbrev_token(
    tokens: list[Token],
    index: int,
    *,
    sentence_all_upper: bool,
    mixed_case: bool,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "word":
        return None
    nxt = tokens[index + 1] if index + 1 < len(tokens) else None
    has_dot = nxt is not None and nxt.kind == "punct" and nxt.text == "."
    out = expand_abbrev_word(
        tok.text,
        sentence_all_upper=sentence_all_upper,
        has_following_dot=has_dot,
        mixed_case=mixed_case,
    )
    if out is None:
        return None
    skip = {index}
    if has_dot and tok.text + "." in _load_expansions():
        skip.add(index + 1)
    return out, skip