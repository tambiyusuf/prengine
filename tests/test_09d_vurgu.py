"""Görev 09d A: çözümleyici vurgu ve yer adı ekleri."""

from __future__ import annotations

import csv
from importlib.resources import files
from pathlib import Path

from prengine.text.stress import add_stress, stressed_syllable
from prengine.text.syllables import syllabify
from prengine.text.tokens import lower_tr

_STRESS = "\u02c8"
_VERI = Path(__file__).resolve().parent / "veri" / "vurgu_ekleri.tsv"


def _sondan(word: str) -> int:
    syls = syllabify(lower_tr(word).replace("'", ""))
    return len(syls) - stressed_syllable(word)


def test_vurgu_ekleri_tsv():
    with _VERI.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            word = row["word"].strip()
            beklenen = int(row["stress"].strip()) - 1
            assert stressed_syllable(word) == beklenen, word


def test_yer_adi_li_ekleri():
    assert add_stress("Edirneli") == "E" + _STRESS + "dirneli"
    assert add_stress("Alanyalı") == "A" + _STRESS + "lanyalı"
    assert add_stress("Bursalı") == _STRESS + "Bursalı"
    assert add_stress("İstanbullular") == "İs" + _STRESS + "tanbullular"


def test_gunluk_sozcuk_yer_adi_degil():
    for cümle, kelime, sondan in (
        ("Merkez kapalı.", "merkez", 1),
        ("Yıldırım düştü.", "yıldırım", 1),
        ("Defne geldi.", "defne", 1),
    ):
        idx = stressed_syllable(kelime)
        syls = syllabify(kelime)
        assert len(syls) - idx == sondan, cümle