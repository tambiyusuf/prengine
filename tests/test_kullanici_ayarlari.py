"""custom_dict, strict ve chunk_text."""

from __future__ import annotations

import random

import pytest

from prengine import chunk_text, normalize_text, prepare, to_ipa

_SOZLUK = {"Nvidia": "envidya", "IT": "ay ti", "Red Bull": "red bul", "C++": "si artı artı"}


@pytest.mark.parametrize(
    ("girdi", "beklenen"),
    [
        ("NVIDIA'nın kartı", "envidya'nın kartı"),
        ("nvidia ve Nvidia", "envidya ve envidya"),
        ("IT ekibi it gördü", "ay ti ekibi it gördü"),
        ("RED BULL içti", "red bul içti"),
        ("C++ dersi", "si artı artı dersi"),
        ("nvidiacı", "nvidiacı"),
    ],
)
def test_sozluk(girdi, beklenen):
    assert normalize_text(girdi, custom_dict=_SOZLUK) == beklenen
    assert prepare(girdi, "xtts", custom_dict=_SOZLUK) == beklenen
    assert to_ipa(girdi, custom_dict=_SOZLUK) == to_ipa(beklenen)


def test_sozluk_hatali_girdi():
    with pytest.raises(ValueError):
        normalize_text("a", custom_dict={" ": "b"})
    with pytest.raises(TypeError):
        normalize_text("a", custom_dict={"a": 1})


@pytest.mark.parametrize("profil", ["kokoro", "piper", "styletts2", "vits", "f5tts", "xtts"])
def test_strict(profil):
    metin = "🙂 Merhaba 日本!"
    assert prepare(metin, profil) == prepare("Merhaba!", profil)
    with pytest.raises(ValueError, match="konum 0.*konum 10"):
        prepare(metin, profil, strict=True)
    prepare("Fiyat ₺5, 20 °C, 10 m², “tamam” – peki…", profil, strict=True)


def test_yabanci_harf_sozcugu_bolmez():
    assert to_ipa("kafe") == "kaˈfe"
    assert to_ipa("café") == "kaˈfe"
    assert to_ipa("cafe") == "kaˈfe"
    assert to_ipa("kafede") == "kafeˈde"
    assert to_ipa("cafede") == "kafeˈde"
    assert to_ipa("kafeler") == "kafeˈleɾ"
    assert to_ipa("Café'ye") == "kafeˈje"
    assert to_ipa("Strauß") == to_ipa("Strauss")


def test_cumle_sinirlari():
    metin = (
        "Dr. Ali Bey geldi. 5. Cadde'de durdu. Saat 10.30'da çıktı! "
        "Neden mi? M. Kemal yazdı. IV. Murat öldü."
    )
    assert chunk_text(metin, 40) == [
        "Dr. Ali Bey geldi. 5. Cadde'de durdu.",
        "Saat 10.30'da çıktı! Neden mi?",
        "M. Kemal yazdı. IV. Murat öldü.",
    ]
    assert chunk_text("Bir.\n\nİki.") == ["Bir.", "İki."]
    assert chunk_text("") == []
    with pytest.raises(ValueError):
        chunk_text("a", 0)


def test_parcalar_metni_korur():
    parcalar = ["ali", "Dr.", "5.", "geldi.", "ve", "sonra,", "Kim?", "\n\n", "çokuzunbirsözcük"]
    rastgele = random.Random(0)
    for _ in range(1000):
        metin = " ".join(rastgele.choices(parcalar, k=rastgele.randint(1, 30)))
        sinir = rastgele.randint(1, 40)
        cikan = chunk_text(metin, sinir)
        assert all(0 < len(p) <= sinir for p in cikan)
        assert "".join("".join(cikan).split()) == "".join(metin.split())
