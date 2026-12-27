"""Görev 07: cümle düzeyinde IPA."""

from __future__ import annotations

import csv
from pathlib import Path

from prengine import to_ipa

_VERI = Path(__file__).resolve().parent / "veri" / "cumle.tsv"


def _ornekler() -> list[tuple[str, str]]:
    with _VERI.open(encoding="utf-8", newline="") as f:
        return [(r["cümle"], r["beklenen"]) for r in csv.DictReader(f, delimiter="\t")]


def test_cumle_tsv():
    for cumle, beklenen in _ornekler():
        assert to_ipa(cumle) == beklenen, f"girdi={cumle!r}"