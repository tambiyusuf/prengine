"""Görev 03: vurgu kuralları ve tuzaklar."""

from __future__ import annotations

import csv
from importlib.resources import files

from prengine import add_stress
from prengine.text import to_ipa
from prengine.text.stress import stressed_syllable
from prengine.text.syllables import syllabify
from prengine.text.tokens import lower_tr

_STRESS_MARK = "\u02c8"
_DATA = files("prengine.text").joinpath("data")


def _hece_sayisi(yazim: str) -> int:
    return len(syllabify(lower_tr(yazim)))


def _oku_stress_words() -> list[dict[str, str]]:
    with (_DATA / "stress_words.tsv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def _oku_places() -> list[dict[str, str]]:
    with (_DATA / "places.tsv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def _sondan(word: str) -> int:
    syls = syllabify(lower_tr(word).replace("'", ""))
    idx = stressed_syllable(word)
    return len(syls) - idx


def test_stress_words_tsv():
    satirlar = _oku_stress_words()
    gorulen: set[str] = set()
    for satir in satirlar:
        for alan, deger in satir.items():
            assert deger.strip(), f"boş alan: {alan!r} satır={satir}"
        soz = satir["word"]
        assert soz not in gorulen, f"tekrar eden sözcük: {soz!r}"
        gorulen.add(soz)
        v = int(satir["stress"])
        assert v >= 1
        assert v <= _hece_sayisi(soz), f"stress hece sayısını aşıyor: {soz!r}"


def test_places_tsv():
    satirlar = _oku_places()
    gorulen: set[str] = set()
    for satir in satirlar:
        for alan, deger in satir.items():
            if alan in ("stress", "note") and (deger is None or not str(deger).strip()):
                continue
            assert (deger is not None and str(deger).strip()) or alan in (
                "stress",
                "note",
            ), f"boş alan: {alan!r}"
        ad = satir["name"]
        assert ad not in gorulen, f"tekrar eden yer adı: {ad!r}"
        gorulen.add(ad)
        raw = satir["stress"].strip()
        if not raw:
            continue
        v = int(raw)
        assert v >= 1
        assert v <= _hece_sayisi(ad), f"stress hece sayısını aşıyor: {ad!r}"


def test_stress_words_add_stress():
    assert add_stress("Türkçe") == _STRESS_MARK + "türkçe"
    assert add_stress("İngilizce") == "ingi" + _STRESS_MARK + "lizce"
    assert add_stress("Almanca") == "al" + _STRESS_MARK + "manca"
    assert add_stress("bence") == _STRESS_MARK + "bence"
    assert add_stress("güzelce") == "gü" + _STRESS_MARK + "zelce"
    assert add_stress("sabahleyin") == "sa" + _STRESS_MARK + "bahleyin"
    assert add_stress("akşamleyin") == "ak" + _STRESS_MARK + "şamleyin"
    assert add_stress("geceleyin") == "ge" + _STRESS_MARK + "celeyin"
    assert add_stress("düşünce") == "düşün" + _STRESS_MARK + "ce"
    assert add_stress("pirince") == "pirin" + _STRESS_MARK + "ce"


def test_places_add_stress():
    assert add_stress("Eskişehir") == "es" + _STRESS_MARK + "kişehir"
    assert add_stress("Gaziantep") == "ga" + _STRESS_MARK + "ziantep"
    assert add_stress("Kahramanmaraş") == "kahra" + _STRESS_MARK + "manmaraş"
    assert add_stress("İngiltere") == "ingil" + _STRESS_MARK + "tere"
    assert add_stress("Amerika") == "a" + _STRESS_MARK + "merika"
    assert add_stress("Hakkâri") == "hak" + _STRESS_MARK + "kâri"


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
    assert _sondan("kaydı") == 1
    assert _sondan("duydu") == 1
    assert _sondan("damadı") == 1
    assert _sondan("bulurum") == 2
    assert _sondan("kararım") == 2
    assert _sondan("erken") == 1


def test_gecmis_ve_genis_zaman_vurgu():
    for w in ("geldi", "gördü", "verdi", "kaldı"):
        assert _sondan(w) == 1, w
    assert _sondan("gelirdi") == 2
    for w in ("getirdi", "bitirdi", "yaptırdı", "kaldırdı"):
        assert _sondan(w) == 1, w
    for w in ("getirsin", "versin", "dursun", "görsün", "yaptırsın"):
        assert _sondan(w) == 1, w
    assert _sondan("gelirsin") == 2


def test_ettirgen_ve_sartli_genis_zaman():
    assert _sondan("yaptırırdı") == 2
    assert _sondan("getirirdi") == 2


def test_kisi_eki_gelecek_mis_genis():
    assert _sondan("geleceğim") == 3
    assert _sondan("geleceksin") == 3
    assert _sondan("gelmişim") == 2
    assert _sondan("bulurum") == 2


def test_ek_fiil_vurgu_korunur():
    assert _sondan("hastaydı") == 2
    assert _sondan("gelmişti") == 2
    assert _sondan("gidecekti") == 2
    assert _sondan("geliyordu") == 2


def test_tuzak_liste_ve_istisna_sondan():
    assert _sondan("düşünce") == 1
    assert _sondan("pirince") == 1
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
    assert to_ipa("gelmedi", stress=True).index(_STRESS_MARK) < to_ipa(
        "gelmedi", stress=False
    ).index("m")


def test_tek_hece_vurgulanir():
    assert add_stress("kar").startswith(_STRESS_MARK)