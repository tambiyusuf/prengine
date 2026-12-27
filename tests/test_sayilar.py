"""Görev 05: sayılar ve ekleri."""

from __future__ import annotations

from prengine.text import normalize_text
from prengine.text.numbers import int_to_words


def test_int_to_words_temel():
    assert int_to_words(0) == "sıfır"
    assert int_to_words(10) == "on"
    assert int_to_words(11) == "on bir"
    assert int_to_words(100) == "yüz"
    assert int_to_words(101) == "yüz bir"
    assert int_to_words(1000) == "bin"
    assert int_to_words(1001) == "bin bir"
    assert int_to_words(1100) == "bin yüz"
    assert int_to_words(2000) == "iki bin"
    assert int_to_words(1_000_000) == "bir milyon"
    assert int_to_words(-7) == "eksi yedi"


def test_normalize_sayilar_ve_ekler():
    assert normalize_text("3,05") == "üç virgül sıfır beş"
    assert normalize_text("0,5") == "sıfır virgül beş"
    assert normalize_text("3,5") in ("üç buçuk", "üç virgül beş")
    assert normalize_text("4'ü") == "dördü"
    assert normalize_text("6'sı") == "altısı"
    assert normalize_text("40'a").startswith("kırk")
    assert normalize_text("1923'te") == "bin dokuz yüz yirmi üçte"
    assert normalize_text("2'nci") == "ikinci"
    assert normalize_text("5'er") == "beşer"
    assert normalize_text("1/2") == "bir bölü iki"
    assert normalize_text("10-15 kişi") == "on on beş kişi"
    assert normalize_text("%10'u") == "yüzde onu"
    assert normalize_text("%25") == "yüzde yirmi beş"


def test_normalize_sira_ve_buyuk_harf():
    assert normalize_text("3. kat") == "üçüncü kat"
    assert normalize_text("Toplam 25.") == "Toplam yirmi beş."
    assert normalize_text("Sonuç 3,5.") == "Sonuç üç buçuk."
    assert normalize_text("Yaşı 25. Sonra gitti.") == "Yaşı yirmi beş. Sonra gitti."
    assert normalize_text("Kitap") == "Kitap"


def test_normalize_olcek_ornekleri():
    assert normalize_text("2.500 kişi") == "iki bin beş yüz kişi"
    assert normalize_text("12,75") == "on iki virgül yetmiş beş"
    assert normalize_text("-3") == "eksi üç"
    assert normalize_text("3/4") == "üç bölü dört"
    assert normalize_text("100'er") == "yüzer"
    assert normalize_text("1001'inci") == "bin birinci"
    assert normalize_text("7'nci") == "yedinci"
    assert normalize_text("5. sınıf") == "beşinci sınıf"
    assert normalize_text("05321234567") == " ".join(
        int_to_words(int(ch)) for ch in "05321234567"
    )