"""Görev 09d B: kesir, aralık ve simge normalizasyonu."""

from __future__ import annotations

from prengine import normalize_text


def test_kesir_ve_bucuk():
    assert normalize_text("1/2 kilo un") == "yarım kilo un"
    assert normalize_text("1/4 ekmek") == "çeyrek ekmek"
    assert normalize_text("1 1/2 saat") == "bir buçuk saat"
    assert normalize_text("3/4") == "üç bölü dört"
    assert normalize_text("1/2") == "bir bölü iki"
    assert normalize_text("½ litre süt") == "yarım litre süt"


def test_aralik_ve_islem():
    assert normalize_text("10–20 dakika") == "on yirmi dakika"
    assert normalize_text("10-20 dakika") == "on yirmi dakika"
    assert normalize_text("2+2=4") == "iki artı iki eşittir dört"
    assert normalize_text("3 × 5") == "üç çarpı beş"
    assert normalize_text("Ali & Veli") == "Ali ve Veli"


def test_birim_ve_roma():
    assert normalize_text("5 mg") == "beş miligram"
    assert normalize_text("250 ml su") == "iki yüz elli mililitre su"
    assert normalize_text("80 m² ev") == "seksen metrekare ev"
    assert normalize_text("90 km/sa") == "doksan kilometre saat"
    assert normalize_text("XX. yüzyıl") == "yirminci yüzyıl"
    assert normalize_text("XIX. yüzyılda") == "on dokuzuncu yüzyılda"
    assert normalize_text("IV. bölümün") == "dördüncü bölümün"
    assert normalize_text("XX. yüzyılın") == "yirminci yüzyılın"
    assert normalize_text("V. bölüm") == "beşinci bölüm"
    assert normalize_text("TBMM toplandı.") == "te be me me toplandı."
    assert normalize_text("IV. sıra") == "IV. sıra"
    assert normalize_text("M. Kemal") == "M. Kemal"