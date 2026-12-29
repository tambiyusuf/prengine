"""Para ekleri, e-posta ve web adresleri."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from prengine import normalize_text

_VERI = Path(__file__).resolve().parent / "veri" / "adres_para.tsv"
with _VERI.open(encoding="utf-8", newline="") as _f:
    _SATIRLAR = [
        (r["girdi"], r["beklenen"])
        for r in csv.DictReader(_f, delimiter="\t", quoting=csv.QUOTE_NONE)
    ]


@pytest.mark.parametrize(("girdi", "beklenen"), _SATIRLAR)
def test_adres_para(girdi, beklenen):
    assert normalize_text(girdi) == beklenen
