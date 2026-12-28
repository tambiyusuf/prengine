"""Görev 06 B: tarih, birim ve kısaltma normalizasyonu."""

from __future__ import annotations

import random

from prengine import normalize_text, to_ipa


def test_tarih_gecerli_ve_gecersiz():
    assert (
        normalize_text("Randevu 12/04/2023.")
        == "Randevu on iki nisan iki bin yirmi üç."
    )
    assert normalize_text("45.13.2024") == (
        "kırk beş on üç iki bin yirmi dört"
    )


def test_saat_gecerli_gecersiz_ve_skor():
    assert normalize_text("Alarm 08:15") == "Alarm sekiz on beş"
    assert normalize_text("Maç 25:70 bitti") == "Maç yirmi beş yetmiş bitti"
    assert normalize_text("Setler 2:1") == "Setler iki bir"


def test_birim_ve_para_sayi_once():
    assert normalize_text("Ücret 80,25 TL.") == (
        "Ücret seksen lira yirmi beş kuruş."
    )
    assert normalize_text("Yürüdük 8 km") == "Yürüdük sekiz kilometre"
    assert normalize_text("n harfi") == "n harfi"


def test_kisaltma_ve_tek_harf():
    assert normalize_text("O geldi") == "O geldi"
    assert normalize_text("A planı") == "A planı"
    assert normalize_text("ÇOK güzel") == "ÇOK güzel"
    assert normalize_text("Prof. Dr. Ayşe geldi.") == (
        "profesör doktor Ayşe geldi."
    )


def test_roma_ve_sira():
    assert normalize_text("III. Selim") == "üçüncü Selim"
    assert normalize_text("IV. sıra") == "IV. sıra"
    assert normalize_text("I. Murat") == "birinci Murat"
    assert normalize_text("XXIV.") == "yirmi dördüncü"


def test_roma_ivx_degil_veya_kisaltma():
    assert normalize_text("Cevap C.") == "Cevap C."
    assert normalize_text("M. Kemal") == "M. Kemal"
    assert normalize_text("C. Ronaldo") == "C. Ronaldo"
    assert normalize_text("Yeni CD.") == "Yeni ce de."


def test_kisaltma_kesme_ve_sicaklik():
    assert normalize_text("NATO'ya") == "NATO'ya"
    assert normalize_text("TDK'nin") == "te de ke nin"
    assert normalize_text("20°C") == "yirmi derece"
    assert normalize_text("25°C'de kaynar.") == "yirmi beş derecede kaynar."
    assert normalize_text("25 C sınıfı") == "yirmi beş C sınıfı"
    assert normalize_text("5 Cem geldi") == "beş Cem geldi"


def test_gorev17b_gunluk_kurallari():
    assert normalize_text("7/24 açık.") == "yedi yirmi dört açık."
    assert normalize_text("5/24 oranı") == "beş bölü yirmi dört oranı"
    assert normalize_text("MP3 dosyası") == "me pe üç dosyası"
    assert normalize_text("A4 kağıt al.") == "a dört kağıt al."
    assert normalize_text("E-5 kapalı.") == "e beş kapalı."
    assert normalize_text("Saat 14.30'da buluşalım.") == (
        "Saat on dört otuzda buluşalım."
    )
    assert normalize_text("Fiyat 14.30") == "Fiyat on dört virgül otuz"
    assert normalize_text("2 sn bekle.") == "iki saniye bekle."
    assert normalize_text("Sn. kapalı.") == "Sn. kapalı."
    assert normalize_text("Sıcaklık +5 oldu.") == "Sıcaklık artı beş oldu."
    assert normalize_text("Vitamin C al.") == "Vitamin C al."
    assert normalize_text("Cevap C.") == "Cevap C."
    assert normalize_text("IV. sıra") == "IV. sıra"
    assert normalize_text("Avrupa'da") == "Avrupa'da"


def test_gorev17a_saat_araligi_para_ve_eksi():
    assert (
        normalize_text("Toplantı 14:00-15:30 arası.")
        == "Toplantı on dört on beş otuz arası."
    )
    assert (
        normalize_text("Fiyat 1.299,99 TL.")
        == "Fiyat bin iki yüz doksan dokuz lira doksan dokuz kuruş."
    )
    assert normalize_text("Fiyatı 250₺ oldu.") == "Fiyatı iki yüz elli lira oldu."
    assert normalize_text("Bu 100$ eder.") == "Bu yüz dolar eder."
    assert (
        normalize_text("15 Mart 2024 Cuma günü geldi.")
        == "on beş Mart iki bin yirmi dört Cuma günü geldi."
    )
    assert normalize_text("İZMİR") == "İZMİR"
    assert normalize_text("İZMİR'den") == "İZMİR'den"
    assert normalize_text("TRABZON'a") == "TRABZON'a"
    assert normalize_text("İSTANBUL'da") == "İSTANBUL'da"
    assert normalize_text("TBMM'ye") == "te be me me ye"


def test_buyuk_harf_cumle_istisnasi():
    assert normalize_text("ANKARA") == "ANKARA"
    assert normalize_text("EFENDİM DİKKAT") == "EFENDİM DİKKAT"


def test_sinavda_coken_yuzde_binlik_nokta():
    assert normalize_text("%1.250 arttı") == "yüzde bin iki yüz elli arttı"


def test_normalize_sayilarda_5000_tohum():
    pieces = [
        "5",
        "12",
        "0",
        "1.234",
        "12,5",
        "%3",
        "₺10",
        "$5",
        "25°C",
        "1/2",
        "3-5",
        "5'er",
        "a",
        "",
        "%1.250",
    ]
    rng = random.Random(0)
    for _ in range(5000):
        n = rng.randint(1, 8)
        metin = "".join(rng.choice(pieces) for _ in range(n))
        normalize_text(metin)
        to_ipa(metin)


def test_normalize_ikinci_kez_degismez():
    ornekler = [
        "20.06.2022'te",
        "yüz lira",
        "on kilometre",
        "NATO",
        "üçüncü Ali",
    ]
    for metin in ornekler:
        bir = normalize_text(metin)
        iki = normalize_text(bir)
        assert bir == iki, f"tekrar normalize değişti: {metin!r}"


def test_onde_para_simgesi_buyuk_sayi():
    assert normalize_text("Bütçe €2 milyon.") == "Bütçe iki milyon euro."
    assert (
        normalize_text("$1,5 milyar gelir")
        == "bir buçuk milyar dolar gelir"
    )
    assert normalize_text("₺40 bin ödedi") == "kırk bin lira ödedi"
    assert normalize_text("€50 ödedim") == "elli euro ödedim"
    assert normalize_text("1,5 milyar dolar") == "bir buçuk milyar dolar"
    assert normalize_text("1,5 trilyon") == "bir buçuk trilyon"
    assert normalize_text("$1,5 milyon") == "bir buçuk milyon dolar"
    assert normalize_text("€2 milyon") == "iki milyon euro"


def test_gorev18_bosluk_ve_tirnak():
    assert normalize_text("Kahve (sıcak).") == "Kahve sıcak."
    assert (
        normalize_text('Kahve (sıcak). "Gel", dedi.')
        == 'Kahve sıcak. Gel, dedi.'
    )
    assert normalize_text('"Gel", dedi.') == "Gel, dedi."


def test_gorev18_idempotent_gunluk():
    import csv
    from pathlib import Path

    veri = Path(__file__).resolve().parent / "veri"
    for name in ("gunluk.tsv", "gunluk2.tsv"):
        path = veri / name
        with path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                bir = normalize_text(row["girdi"])
                iki = normalize_text(bir)
                assert bir == iki, f"{name} tekrar: {row['girdi']!r}"