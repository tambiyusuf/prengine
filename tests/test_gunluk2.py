"""Görev 18: gunluk2 kısaltma ve düzeltme örnekleri."""

from __future__ import annotations

import csv
import re
import time
from pathlib import Path

from prengine import normalize_text
from prengine.text.tokens import lower_tr

_VERI = Path(__file__).resolve().parent / "veri" / "gunluk2.tsv"


def _karsilastir(metin: str) -> str:
    s = lower_tr(metin)
    s = re.sub(r"[.,?!:;…\"'«»()—–\-\[\]{}<>]", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _ornekler() -> list[tuple[str, str]]:
    with _VERI.open(encoding="utf-8", newline="") as f:
        return [(r["girdi"], r["beklenen"]) for r in csv.DictReader(f, delimiter="\t")]


def test_gunluk2_tsv():
    bas = time.perf_counter()
    for girdi, beklenen in _ornekler():
        cikan = normalize_text(girdi)
        assert _karsilastir(cikan) == _karsilastir(beklenen), (
            f"girdi={girdi!r} beklenen={beklenen!r} cikan={cikan!r}"
        )
    sure = time.perf_counter() - bas
    test_gunluk2_tsv._ortalama_sure = sure / 45  # type: ignore[attr-defined]