"""Hata ve uyarı metinleri."""

from __future__ import annotations

import subprocess
import sys
import warnings

import pytest

from prengine import chunk_text, normalize_text, prepare, to_ipa
from prengine.profiles import Profile


def _mesaj(hata: BaseException) -> str:
    return str(hata)


def test_normalize_text_metin_turu():
    with pytest.raises(TypeError) as exc:
        normalize_text(None)  # type: ignore[arg-type]
    assert _mesaj(exc.value) == (
        "normalize_text: metin bekleniyor, NoneType geldi; str türünde bir değer verin."
    )


def test_normalize_text_custom_dict_turu():
    with pytest.raises(TypeError) as exc:
        normalize_text("a", custom_dict=[])  # type: ignore[arg-type]
    assert "normalize_text: custom_dict sözlük bekleniyor" in _mesaj(exc.value)


def test_to_ipa_metin_turu():
    with pytest.raises(TypeError) as exc:
        to_ipa(1)  # type: ignore[arg-type]
    assert _mesaj(exc.value) == (
        "to_ipa: metin bekleniyor, int geldi; str türünde bir değer verin."
    )


def test_prepare_metin_turu():
    with pytest.raises(TypeError) as exc:
        prepare(b"x", "kokoro")  # type: ignore[arg-type]
    assert "prepare: metin bekleniyor" in _mesaj(exc.value)


def test_chunk_text_metin_turu():
    with pytest.raises(TypeError) as exc:
        chunk_text(None)  # type: ignore[arg-type]
    assert _mesaj(exc.value) == (
        "chunk_text: metin bekleniyor, NoneType geldi; str türünde bir değer verin."
    )


def test_custom_dict_deger_turu():
    with pytest.raises(TypeError) as exc:
        normalize_text("a", custom_dict={"a": 1})
    assert _mesaj(exc.value) == (
        "custom_dict değeri metin olmalı: 1 (int); örnek: {'Nvidia': 'envidya'}"
    )


def test_custom_dict_anahtar_turu():
    with pytest.raises(TypeError) as exc:
        normalize_text("a", custom_dict={1: "b"})  # type: ignore[dict-item]
    assert _mesaj(exc.value) == (
        "custom_dict anahtarı metin olmalı: 1 (int); örnek: {'Nvidia': 'envidya'}"
    )


def test_custom_dict_bos_anahtar():
    with pytest.raises(ValueError) as exc:
        normalize_text("a", custom_dict={" ": "b"})
    assert "custom_dict içinde boş anahtar var" in _mesaj(exc.value)
    assert "örnek: {'Nvidia': 'envidya'}" in _mesaj(exc.value)


def test_chunk_max_chars():
    with pytest.raises(ValueError) as exc:
        chunk_text("a", 0)
    assert _mesaj(exc.value) == (
        "chunk_text: max_chars en az 1 olmalı, 0 geldi; örneğin max_chars=250 kullanın."
    )


def test_prepare_strict_sembol():
    with pytest.raises(ValueError) as exc:
        prepare("🙂", "kokoro", strict=True)
    mesaj = _mesaj(exc.value)
    assert mesaj.startswith("prepare (kokoro): izin verilmeyen sembol:")
    assert "konum 0" in mesaj
    assert "strict=False" in mesaj


def test_prepare_strict_profil_izinli_kumesi():
    dar = Profile(
        name="deneme",
        input="phoneme",
        stress=True,
        symbol_map={},
        allowed=frozenset("a"),
        sample_rate=1,
        source="test",
    )
    with pytest.raises(ValueError) as exc:
        prepare("masa", dar, strict=True)
    mesaj = _mesaj(exc.value)
    assert "prepare (deneme): izin verilmeyen sembol:" in mesaj
    assert "custom_dict" in mesaj


def test_prepare_non_strict_tek_uyari():
    metin = "🙂 Merhaba"
    with warnings.catch_warnings(record=True) as kayit:
        warnings.simplefilter("always")
        cikan = prepare(metin, "kokoro", strict=False)
    assert cikan == prepare("Merhaba", "kokoro")
    assert len(kayit) == 1
    uyari = str(kayit[0].message)
    assert "prepare (kokoro): atlanan semboller:" in uyari
    assert "konum 0" in uyari
    assert "strict=True" in uyari
    assert "\n" not in uyari.strip()


def test_prepare_non_strict_cok_sembol_ozeti():
    metin = "🙂🙂🙂🙂🙂🙂"
    with warnings.catch_warnings(record=True) as kayit:
        warnings.simplefilter("always")
        prepare(metin, "kokoro")
    uyari = str(kayit[0].message)
    assert "(toplam 6)" in uyari
    assert uyari.count("konum") == 5


def _cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "prengine.cli", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_cli_prepare_uyari_stderr():
    sonuc = _cli("prepare", "🙂", "--profile", "kokoro")
    assert sonuc.returncode == 0
    assert sonuc.stderr.count("\n") <= 1
    assert "prepare (kokoro): atlanan semboller:" in sonuc.stderr
    assert "strict=True" in sonuc.stderr


def test_cli_sozluk_dosya_yok(tmp_path):
    yol = tmp_path / "yok.tsv"
    sonuc = _cli("normalize", "a", "--dict", str(yol))
    assert sonuc.returncode == 2
    assert _mesaj_from_stderr(sonuc) == (
        f"sözlük dosyası bulunamadı: {yol}; "
        "her satır yazım<sekme>okunuş biçiminde UTF-8 TSV olmalı "
        "(örnek: Nvidia<TAB>envidya)"
    )


def _mesaj_from_stderr(sonuc: subprocess.CompletedProcess[str]) -> str:
    return sonuc.stderr.strip()


def test_cli_sozluk_sekme_yok(tmp_path):
    yol = tmp_path / "bad.tsv"
    yol.write_text("sekme yok\n", encoding="utf-8")
    sonuc = _cli("normalize", "a", "--dict", str(yol))
    assert sonuc.returncode == 2
    mesaj = _mesaj_from_stderr(sonuc)
    assert f"sözlük dosyası {yol}, satır 1: sekme yok" in mesaj
    assert "yazım<sekme>okunuş" in mesaj