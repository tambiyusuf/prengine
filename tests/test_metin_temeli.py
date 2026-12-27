"""Görev 01: metin hazırlığı, parçalama ve heceleme."""

from prengine.text import normalize_text, syllabify, to_ipa
from prengine.text.tokens import lower_tr, prepare_text, tokenize

_SYLLABLE_CASES = {
    "araba": ["a", "ra", "ba"],
    "kitap": ["ki", "tap"],
    "saat": ["sa", "at"],
    "Türkçe": ["Türk", "çe"],
    "kontrol": ["kont", "rol"],
    "elektrik": ["e", "lekt", "rik"],
    "sporcu": ["spor", "cu"],
    "altlık": ["alt", "lık"],
    "Avrupa": ["Av", "ru", "pa"],
    "program": ["prog", "ram"],
    "tren": ["tren"],
    "İstanbul": ["İs", "tan", "bul"],
}


def test_lower_tr_buyuk_harf():
    assert lower_tr("ISPARTA") == "ısparta"
    assert lower_tr("İZMİR") == "izmir"


def test_lower_tr_ayrik_noktali_i():
    assert lower_tr("i\u0307zmir") == "izmir"


def test_prepare_text_kesmeler():
    assert prepare_text("kitap\u2019ta") == "kitap'ta"
    assert prepare_text("dr\u2018ay") == "dr'ay"


def test_normalize_ve_ipa_simdi():
    assert normalize_text("Kitap") == "kitap"
    assert to_ipa("Kitap", stress=False) == "citap"
    assert to_ipa("Kitap", stress=False) == "citap"
    assert "\u02c8" in to_ipa("Kitap", stress=True)


def test_syllabify_ornekler():
    for word, expected in _SYLLABLE_CASES.items():
        assert syllabify(word) == expected
        assert "".join(syllabify(word)) == word


def test_syllabify_kenar():
    assert syllabify("") == []
    assert syllabify("TBMM") == ["TBMM"]
    assert syllabify("Dr") == ["Dr"]


def test_tokenize_parcalar():
    metin = "Saat 14:30."
    hazir = prepare_text(metin)
    parcalar = tokenize(metin)
    assert [p.text for p in parcalar] == ["Saat", "14:30", "."]
    assert [p.kind for p in parcalar] == ["word", "number", "punct"]
    for p in parcalar:
        assert hazir[p.start : p.end] == p.text


def test_tokenize_birlesik_sayilar():
    ornekler = [
        ("15.03.2024", "number"),
        ("3,5", "number"),
        ("1.250.000", "number"),
        ("14:30'da", "number"),
        ("1923'te", "number"),
        ("%10'u", "number"),
        ("₺250", "number"),
        ("TDK'nin", "word"),
    ]
    for parca, kind in ornekler:
        tokens = tokenize(parca)
        assert len(tokens) == 1
        assert tokens[0].text == parca
        assert tokens[0].kind == kind


def test_tokenize_kapsar():
    metin = "TDK'nin %10'u ucu\u201840\u2019."
    hazir = prepare_text(metin)
    parcalar = tokenize(metin)
    birlesik = []
    for p in parcalar:
        birlesik.append(p.text)
        assert hazir[p.start : p.end] == p.text
    assert "".join(birlesik) == hazir.replace(" ", "")
    for i, p in enumerate(parcalar):
        if i:
            aralik = hazir[parcalar[i - 1].end : p.start]
            assert all(ch.isspace() for ch in aralik)