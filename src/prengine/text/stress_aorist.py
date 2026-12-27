"""Geniş zaman gövdesi tanıma; kök listesi veri dosyasından."""

from __future__ import annotations

import csv
from importlib.resources import files

from prengine.text.suffixes import AORIST_STEM_ENDINGS, CAUSATIVE_STEM_ENDINGS
from prengine.text.tokens import lower_tr

_VOWELS = frozenset("aeıioöuüâîû")
_NOT_AORIST: set[str] | None = None


def _load_not_aorist() -> set[str]:
    global _NOT_AORIST
    if _NOT_AORIST is not None:
        return _NOT_AORIST
    path = files("prengine.text").joinpath("data/not_aorist_r_stems.tsv")
    with path.open(encoding="utf-8", newline="") as f:
        _NOT_AORIST = {row["stem"].strip() for row in csv.DictReader(f, delimiter="\t")}
    return _NOT_AORIST


def _ends_causative(stem: str) -> bool:
    return stem.endswith(CAUSATIVE_STEM_ENDINGS)


def _is_aorist_ending(stem: str) -> bool:
    return stem.endswith(AORIST_STEM_ENDINGS)


def is_aorist_stem(stem: str) -> bool:
    lw = lower_tr(stem)
    if not _is_aorist_ending(lw):
        return False
    if lw in _load_not_aorist():
        return False
    if _ends_causative(lw):
        inner = lw[:-2]
        if _ends_causative(inner):
            return True
        return False
    return True


def vowel_count(word: str) -> int:
    return sum(1 for ch in lower_tr(word) if ch in _VOWELS)