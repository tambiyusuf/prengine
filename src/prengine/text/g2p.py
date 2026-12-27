"""Yazımdan sözcük düzeyinde fonem listesi."""

from __future__ import annotations

from prengine.text.lexicon import apply_spelling, find_root
from prengine.text.syllables import syllabify
from prengine.text.tokens import lower_tr

_LENGTH = "\N{MODIFIER LETTER TRIANGULAR COLON}"

VOWEL_PHONES: dict[str, str] = {
    "a": "a",
    "e": "e",
    "ı": "ɯ",
    "i": "i",
    "o": "o",
    "ö": "œ",
    "u": "u",
    "ü": "y",
    "â": "a",
    "î": "i",
    "û": "u",
}

CONSONANT_PHONES: dict[str, str] = {
    "b": "b",
    "c": "dʒ",
    "ç": "tʃ",
    "d": "d",
    "f": "f",
    "h": "h",
    "j": "ʒ",
    "l": "l",
    "m": "m",
    "n": "n",
    "p": "p",
    "r": "ɾ",
    "s": "s",
    "ş": "ʃ",
    "t": "t",
    "v": "v",
    "y": "j",
    "z": "z",
}

FOREIGN_LETTERS: dict[str, list[str]] = {
    "q": ["k"],
    "w": ["v"],
    "x": ["ks"],
}

THIN_VOWELS = frozenset("eiöüî")
_VOWEL_CHARS = frozenset(VOWEL_PHONES) | frozenset("aeıioöuüâîû")
_VOWEL_PHONE_SET = frozenset("aeɯioœuy")

LATIN_G = "\N{LATIN SMALL LETTER G}"

_HARD_G = "\N{LATIN SMALL LETTER SCRIPT G}"


def _syllable_vowel(syl: str) -> str | None:
    for ch in syl:
        if ch in VOWEL_PHONES:
            return ch
    return None


def _kg_phone(ch: str, syl_vowel: str | None, next_ch: str | None) -> str:
    if ch not in ("k", "g"):
        msg = f"beklenen k veya g, gelen {ch!r}"
        raise ValueError(msg)

    if next_ch in ("â", "û"):
        return "c" if ch == "k" else "ɟ"

    if syl_vowel in ("â", "î", "û"):
        return "c" if ch == "k" else "ɟ"

    if syl_vowel is None or syl_vowel not in THIN_VOWELS:
        return "k" if ch == "k" else _HARD_G

    return "c" if ch == "k" else "ɟ"


def _phones_for_syllable(syl: str) -> list[str]:
    vowel = _syllable_vowel(syl)
    out: list[str] = []
    n = len(syl)

    for i, ch in enumerate(syl):
        if i == 0 and ch == "ğ":
            continue
        if ch == "ğ":
            if out:
                out[-1] = out[-1] + "\N{MODIFIER LETTER TRIANGULAR COLON}"
            continue

        next_ch = syl[i + 1] if i + 1 < n else None

        if ch in VOWEL_PHONES:
            out.append(VOWEL_PHONES[ch])
            continue
        if ch in ("k", "g"):
            out.append(_kg_phone(ch, vowel, next_ch))
            continue
        if ch in CONSONANT_PHONES:
            out.append(CONSONANT_PHONES[ch])
            continue
        if ch in FOREIGN_LETTERS:
            out.extend(FOREIGN_LETTERS[ch])
            continue
        out.append(ch)

    return out


def _apply_length_to_syllable(phones: list[str]) -> None:
    for i in range(len(phones) - 1, -1, -1):
        ph = phones[i]
        if ph.endswith(_LENGTH):
            return
        if ph and ph[0] in _VOWEL_PHONE_SET:
            phones[i] = ph + _LENGTH
            return


def syllable_phones(word: str) -> list[list[str]]:
    metin = lower_tr(apply_spelling(word)).replace("'", "")
    syls = syllabify(metin)
    chunks = [_phones_for_syllable(syl) for syl in syls]
    hit = find_root(word)
    if hit is None:
        return chunks
    root, rest, entry = hit
    n_root = len(syllabify(lower_tr(root)))
    for idx in entry.long_syllables:
        if 0 <= idx < len(chunks):
            _apply_length_to_syllable(chunks[idx])
    if entry.lengthen and rest and rest[0] in _VOWEL_CHARS and n_root > 0:
        _apply_length_to_syllable(chunks[n_root - 1])
    return chunks


def word_to_phones(word: str) -> list[str]:
    phones: list[str] = []
    for chunk in syllable_phones(word):
        phones.extend(chunk)
    return phones


_STRESS_MARK = "\u02c8"
_OUTPUT_PUNCT = frozenset(",.?!…:;")


def core_phoneme_tokens() -> frozenset[str]:
    tokens: set[str] = set(VOWEL_PHONES.values())
    tokens.update(CONSONANT_PHONES.values())
    for part in FOREIGN_LETTERS.values():
        tokens.update(part)
    # k/g kuralının ürettiği sesler; yazım c dʒ değil
    tokens.update({"c", "k", "ɟ", _HARD_G})
    tokens.add(_LENGTH)
    tokens.add(_STRESS_MARK)
    tokens.add(" ")
    tokens.update(_OUTPUT_PUNCT)
    return frozenset(tokens)


def phones_to_string(phones: list[str]) -> str:
    joined = "".join(phones)
    if LATIN_G in joined:
        msg = f"klavye g çıktıda kalmamalı: {joined!r}"
        raise ValueError(msg)
    return joined