"""Görev 03: vurgu kuralları ve tuzaklar."""

from __future__ import annotations

from prengine import add_stress
from prengine.text import to_ipa
from prengine.text.stress import stressed_syllable
from prengine.text.syllables import syllabify

_STRESS_MARK = "\u02c8"


def _sondan(word: str) -> int:
    syls = syllabify(word.lower().replace("'", ""))
    idx = stressed_syllable(word)
    return len(syls) - idx


def test_tuzak_kok_degil_son_hece():
    for w in (
        "tarla",
        "elma",
        "dolma",
        "akça",
        "bahçe",
        "ayva",
        "mahalle",
        "yayla",
        "başla",
        "söyle",
        "gerek",
        "merak",
    ):
        assert _sondan(w) == 1, w


def test_tuzak_ek_kurallari():
    assert _sondan("gelmedi") == 3
    assert _sondan("gitmiyor") == 3
    assert _sondan("geliyor") == 2
    assert _sondan("emiyor") == 2
    assert _sondan("gömüyor") == 2
    assert _sondan("kitapla") == 2
    assert _sondan("yaparken") == 2
    assert _sondan("gelince") == 2
    assert _sondan("hastaydı") == 2
    assert _sondan("kaydı") == 2
    assert _sondan("duydu") == 2
    assert _sondan("damadı") == 2
    assert _sondan("bulurum") == 2
    assert _sondan("kararım") == 2
    assert _sondan("erken") == 1


def test_tuzak_liste_ve_istisna_kelimeler():
    assert _sondan("düşünce") == 2
    assert _sondan("pirince") == 2
    assert _sondan("Türkçe") == 2
    assert _sondan("akşamleyin") == 3


def test_yer_adi_buyuk_harf():
    assert _sondan("Ankara") == 3
    assert _sondan("Edirne") == 2
    assert _sondan("İstanbul") == 2
    assert _sondan("Hindistan") == 1
    assert _sondan("Avrupa") == 2
    assert _sondan("Osmaniye") == 3
    assert _sondan("Van") == 1
    assert _sondan("Muş") == 1


def test_yer_adi_kucuk_son_hece():
    for w in ("ordu", "van", "ağrı"):
        assert _sondan(w) == 1


def test_add_stress_isaret():
    assert _STRESS_MARK in add_stress("kitapla")
    assert add_stress("kitapla").startswith("ki" + _STRESS_MARK)


def test_to_ipa_stress():
    assert _STRESS_MARK in to_ipa("masa", stress=True)
    assert _STRESS_MARK not in to_ipa("masa", stress=False)
    assert to_ipa("gelmedi", stress=True).index(_STRESS_MARK) < to_ipa("gelmedi", stress=False).index("m")


def test_tek_hece_vurgulanir():
    assert add_stress("kar").startswith(_STRESS_MARK)