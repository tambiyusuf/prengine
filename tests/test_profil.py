"""Görev 08: model profilleri."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from prengine import get_profile, list_profiles, normalize_text, prepare
from prengine.profiles import Profile, _PROFILES

_KOKORO = get_profile("kokoro")
_PIPER = get_profile("piper")
_F5 = get_profile("f5tts")
_XTTS = get_profile("xtts")

_VERI = Path(__file__).resolve().parent / "veri"
_ORNEK_CUMLE = "Çocuklar bahçede oynuyor."


def test_list_ve_bilinmeyen_profil():
    assert set(list_profiles()) == set(_PROFILES)
    with pytest.raises(ValueError, match="geçerli adlar"):
        get_profile("yok-boyle")


def test_ayni_cumle_alti_profil():
    for ad in list_profiles():
        prepare(_ORNEK_CUMLE, ad)


def test_kokoro_dz_cevrimi():
    cikti = prepare(_ORNEK_CUMLE, "kokoro")
    assert "dʒ" not in cikti
    assert "tʃ" not in cikti
    assert "ʤ" in cikti or "t" in cikti


def test_piper_haritasi():
    cikti = prepare("Bekle…", "piper")
    assert "…" not in cikti
    assert "ʤ" not in cikti
    assert "ʧ" not in cikti


def test_metin_profilleri_normalize():
    girdi = "Merhaba, 3 kitap!"
    assert prepare(girdi, _F5) == normalize_text(girdi)
    assert prepare(girdi, _XTTS) == normalize_text(girdi)


def test_bilinmeyen_sembol_raporlar():
    dar = Profile(
        name="deneme",
        input="phoneme",
        stress=True,
        symbol_map={},
        allowed=frozenset("a"),
        sample_rate=1,
        source="test",
    )
    with pytest.raises(ValueError, match="izin verilmeyen sembol") as exc:
        prepare("masa", dar, strict=True)
    mesaj = str(exc.value)
    assert "konum" in mesaj
    assert mesaj.count("konum") >= 2


def test_jandarma_denetime_uyar():
    cumle = "Jandarma garajda."
    for ad, prof in _PROFILES.items():
        if prof.allowed is None:
            continue
        prepare(cumle, ad)


def _oku_okunus_yazimlari() -> list[str]:
    yol = Path(__file__).resolve().parents[1] / "olcum" / "veri" / "okunus.tsv"
    with yol.open(encoding="utf-8", newline="") as f:
        return [row["yazım"].strip() for row in csv.DictReader(f, delimiter="\t")]


def _oku_cumleler() -> list[str]:
    with (_VERI / "cumle.tsv").open(encoding="utf-8", newline="") as f:
        return [row["cümle"].strip() for row in csv.DictReader(f, delimiter="\t")]


def test_okunus_ve_cumle_profil_deneyimi():
    profiller = [ad for ad, p in _PROFILES.items() if p.allowed is not None]
    for yazi in _oku_okunus_yazimlari():
        for ad in profiller:
            prepare(yazi, ad)
    for cumle in _oku_cumleler():
        for ad in profiller:
            prepare(cumle, ad)