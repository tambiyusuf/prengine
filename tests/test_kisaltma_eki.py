"""Harf harf okunan kısaltmaya gelen ek, cümle başındaki açılım ve lira."""

from __future__ import annotations

import pytest

from prengine import normalize_text, to_ipa


@pytest.mark.parametrize(
    "girdi, metin, ipa",
    [
        ("TBMM'nin", "te be me menin", "ˈte ˈbe ˈme meˈnin"),
        ("AVM'lerde", "a ve melerde", "ˈa ˈve meleɾˈde"),
        ("TRT'den", "te re teden", "ˈte ˈɾe teˈden"),
        ("PTT'ler", "pe te teler", "ˈpe ˈte teˈleɾ"),
        ("SMS'leri", "se me seleri", "ˈse ˈme seleˈɾi"),
        ("THY'yle", "te he yeyle", "ˈte ˈhe ˈjejle"),
        ("TBMM'NİN", "te be me menin", "ˈte ˈbe ˈme meˈnin"),
        ("PDF'i", "pe de feyi", "ˈpe de feˈji"),
        ("PDF'in", "pe de fenin", "ˈpe de feˈnin"),
        ("BBC'nin", "bi bi sinin", "ˈbi ˈbi siˈnin"),
    ],
)
def test_ek_son_harfe_bitisir(girdi, metin, ipa):
    assert normalize_text(girdi) == metin
    assert to_ipa(girdi) == ipa


def test_sozcuk_gibi_okunan_kisaltma_degismez():
    assert to_ipa("NATO'da") == "natoˈda"
    assert to_ipa("KOBİ'lerde") == "kobileɾˈde"


def test_adresteki_ek():
    assert normalize_text("ornek.com.tr'ye gir.") == "ornek nokta kom nokta te reye gir."


@pytest.mark.parametrize(
    "girdi, metin",
    [
        ("Dr. Ali geldi.", "Doktor Ali geldi."),
        ("Oran %15. Dr. Ayşe geldi.", "Oran yüzde on beş. Doktor Ayşe geldi."),
        ("Geldi! Prof. Dr. Ali konuştu.", "Geldi! Profesör doktor Ali konuştu."),
        ("Bugün Dr. Ali geldi.", "Bugün doktor Ali geldi."),
    ],
)
def test_cumle_basindaki_acilim(girdi, metin):
    assert normalize_text(girdi) == metin


@pytest.mark.parametrize(
    "girdi, ipa",
    [
        ("5 lira", "ˈbeʃ ˈliɾa"),
        ("100 TL'ye", "ˈjyz ˈliɾaja"),
        ("liranın", "ˈliɾanɯn"),
        ("lirası", "ˈliɾasɯ"),
        ("liradan", "ˈliɾadan"),
    ],
)
def test_lira_ilk_hecede_vurgulu(girdi, ipa):
    assert to_ipa(girdi) == ipa
