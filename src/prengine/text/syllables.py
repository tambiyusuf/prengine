"""Türkçe heceleme."""

from __future__ import annotations

_VOWELS = frozenset("aeıioöuüâîûAEIİOÖUÜÂÎÛ")


def syllable_open(syllable: str) -> bool:
    if not syllable:
        return False
    return syllable[-1] in _VOWELS


def _is_vowel(ch: str) -> bool:
    return ch in _VOWELS


def syllabify(word: str) -> list[str]:
    if not word:
        return []

    nuclei = [i for i, ch in enumerate(word) if _is_vowel(ch)]
    if not nuclei:
        return [word]

    breaks: list[int] = []
    for idx in range(len(nuclei) - 1):
        v_left, v_right = nuclei[idx], nuclei[idx + 1]
        if v_right == v_left + 1:
            breaks.append(v_right)
        else:
            # aradaki ünsüzlerin yalnızca sonuncusu sonraki heceye
            breaks.append(v_right - 1)

    pieces: list[str] = []
    prev = 0
    for brk in breaks:
        pieces.append(word[prev:brk])
        prev = brk
    pieces.append(word[prev:])
    return pieces