"""Büyük harfli addan önceki sayı: sıra mı, cümle sonu mu?"""

from __future__ import annotations

import pytest

from prengine import normalize_text, prepare


@pytest.mark.parametrize(
    ("girdi", "beklenen"),
    [
        ("2. Dünya Savaşı bitti.", "ikinci Dünya Savaşı bitti."),
        ("Babam 2. Dünya Savaşı'nda doğdu.", "Babam ikinci Dünya Savaşı'nda doğdu."),
        ("Ali geldi. 5. Cadde'de durdu.", "Ali geldi. beşinci Cadde'de durdu."),
        ("Atatürk Caddesi 12. Sokak", "Atatürk Caddesi on ikinci Sokak"),
        ("Adres: 5. Cadde", "Adres: beşinci Cadde"),
        ("Yargıtay 3. Dairesi karar verdi.", "Yargıtay üçüncü Dairesi karar verdi."),
        ("Kitabın 2. Bölümü uzun.", "Kitabın ikinci Bölümü uzun."),
        ("Takım 3.Lig'e düştü.", "Takım üçüncü Lig'e düştü."),
        ("2. Abdülhamid tahta çıktı.", "ikinci Abdülhamid tahta çıktı."),
    ],
)
def test_sira_okunur(girdi, beklenen):
    assert normalize_text(girdi) == beklenen


@pytest.mark.parametrize(
    ("girdi", "beklenen"),
    [
        ("Sayı 2. Dünya döndü.", "Sayı iki. Dünya döndü."),
        ("Elimde kalan 2. Dünya küçük.", "Elimde kalan iki. Dünya küçük."),
        ("Sayısı 2. Dünya Savaşı başladı.", "Sayısı iki. Dünya Savaşı başladı."),
        ("Yaşı 25. Sokak sessizdi.", "Yaşı yirmi beş. Sokak sessizdi."),
        ("Sıra no: 5. Cadde boştu.", "Sıra no: beş. Cadde boştu."),
        ("Oran %15. Bölüm bitti.", "Oran yüzde on beş. Bölüm bitti."),
        ("Saat 5. Kat görevlisi geldi.", "Saat beş. Kat görevlisi geldi."),
        ("Kardeşim 5. Katil kaçtı.", "Kardeşim beş. Katil kaçtı."),
        ("1. Metne göre cevaplayın.", "bir. Metne göre cevaplayın."),
    ],
)
def test_cumle_sonu_kalir(girdi, beklenen):
    assert normalize_text(girdi) == beklenen


def test_okunusa_da_gecer():
    assert prepare("2. Dünya Savaşı", "kokoro") == prepare("ikinci Dünya Savaşı", "kokoro")
