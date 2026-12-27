"""Görev 04: istisna kök sözlüğü."""

from __future__ import annotations

import csv
import re
from importlib.resources import files

from prengine.text.lexicon import find_root
from prengine.text.syllables import syllabify
from prengine.text.tokens import lower_tr

_DATA = files("prengine.text").joinpath("data")


def _oku_exceptions() -> list[dict[str, str]]:
    with (_DATA / "exceptions.tsv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def _oku_stress_words() -> set[str]:
    with (_DATA / "stress_words.tsv").open(encoding="utf-8", newline="") as f:
        return {lower_tr(row["word"].strip()) for row in csv.DictReader(f, delimiter="\t")}


def _hece_sayisi(yazim: str) -> int:
    return len(syllabify(lower_tr(yazim)))


def _long_indeksleri(raw: str) -> list[int]:
    raw = raw.strip()
    if not raw:
        return []
    return [int(part.strip()) for part in raw.split(",") if part.strip()]


def test_exceptions_tsv():
    vurgu_soz = _oku_stress_words()
    satirlar = _oku_exceptions()
    gorulen: set[str] = set()
    for satir in satirlar:
        kok = satir["root"].strip()
        assert kok, f"boş kök satırı: {satir!r}"
        assert kok not in gorulen, f"tekrar eden kök: {kok!r}"
        gorulen.add(kok)
        stress_raw = satir["stress"].strip()
        long_raw = satir["long"].strip()
        lengthen_raw = satir["lengthen"].strip()
        assert stress_raw or long_raw or lengthen_raw, f"tüm alanlar boş: {kok!r}"
        if lower_tr(kok) in vurgu_soz:
            assert not stress_raw, f"vurgu stress_words'te, exceptions'ta stress dolu: {kok!r}"
        if stress_raw:
            v = int(stress_raw)
            assert 1 <= v <= _hece_sayisi(kok), f"stress hece sayısını aşıyor: {kok!r}"
        for v in _long_indeksleri(long_raw):
            assert 1 <= v <= _hece_sayisi(kok), f"long hece sayısını aşıyor: {kok!r}"
        if lengthen_raw:
            assert lengthen_raw == "1", f"lengthen yalnızca 1 olabilir: {kok!r}"
    ham = (_DATA / "exceptions.tsv").read_text(encoding="utf-8")
    assert not re.search(r"\n\s*\n", ham), "exceptions.tsv içinde boş satır var"


def test_anne_icinde_an_koku_yok():
    assert find_root("anne") is not None
    assert find_root("an") is None


def test_yumusama_ve_ek_zinciri():
    hit = find_root("kitabı")
    assert hit is not None
    assert hit[0] == "kitap"
    assert hit[1] == "ı"

    hit = find_root("lokantada")
    assert hit is not None
    assert hit[0] == "lokanta"
    assert hit[1] == "da"

    hit = find_root("annemin")
    assert hit is not None
    assert hit[0] == "anne"
    assert hit[1] == "min"

    hit = find_root("annesi")
    assert hit is not None
    assert hit[0] == "anne"
    assert hit[1] == "si"

    hit = find_root("radyosunda")
    assert hit is not None
    assert hit[0] == "radyo"
    assert hit[1] == "sunda"

    assert find_root("kitapsı") is None