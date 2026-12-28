"""Görev 19: genişletilmiş ek çözümlemesi vurgu örnekleri."""

from __future__ import annotations

import csv
from pathlib import Path

from prengine.text.stress import stressed_syllable

_VERI = Path(__file__).resolve().parent / "veri" / "vurgu_ek.tsv"


def test_vurgu_ek_tsv():
    with _VERI.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            sozcuk = row["sozcuk"].strip()
            hece = int(row["hece"].strip())
            assert stressed_syllable(sozcuk) + 1 == hece, sozcuk