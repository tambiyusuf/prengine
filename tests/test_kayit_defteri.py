"""Ses parçalarını yazılarıyla eşleyen kayıt defteri. Ses paketi gerekmez."""

from __future__ import annotations

import json
import subprocess
import sys
import wave

import pytest

from prengine import normalize_text, to_ipa
from prengine.manifest import build_manifest, read_manifest


def _ses(yol, saniye=1.0, yazi=None):
    yol.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(yol), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(8000)
        f.writeframes(b"\0\0" * round(saniye * 8000))
    if yazi is not None:
        yol.with_suffix(".txt").write_text(yazi, encoding="utf-8")


def test_yazi_ve_okunus(tmp_path):
    _ses(tmp_path / "a_0001.wav", 1.5, "Bugün 3 elma\naldık.\n")
    (kayit,) = build_manifest(tmp_path)
    assert (kayit.id, kayit.audio, kayit.duration) == ("a_0001", "a_0001.wav", 1.5)
    assert kayit.text == "Bugün 3 elma aldık."
    assert kayit.normalized == normalize_text(kayit.text) == "Bugün üç elma aldık."
    assert kayit.ipa == to_ipa(kayit.text)
    assert (kayit.speaker, kayit.text_source) == ("speaker_0", "user")
    assert read_manifest(tmp_path) == [kayit]


def test_yazisi_olmayan_ses_defterde_bos_durur(tmp_path):
    _ses(tmp_path / "a.wav")
    _ses(tmp_path / "b.wav", yazi=" \n")
    assert [(k.id, k.text, k.ipa, k.text_source) for k in build_manifest(tmp_path)] == [
        ("a", "", "", ""),
        ("b", "", "", ""),
    ]


def test_alt_klasor_konusmaci_adidir(tmp_path):
    _ses(tmp_path / "ayşe" / "1.wav", yazi="Merhaba.")
    _ses(tmp_path / "mehmet" / "gün1" / "1.wav", yazi="Selam.")
    kayitlar = build_manifest(tmp_path)
    assert [(k.id, k.speaker) for k in kayitlar] == [
        ("ayşe/1", "ayşe"),
        ("mehmet/gün1/1", "mehmet"),
    ]


def test_defterde_turkce_harf_ve_yerel_yol(tmp_path):
    _ses(tmp_path / "a.wav", yazi="Işık çöğür şu.")
    build_manifest(tmp_path)
    satir = (tmp_path / "manifest.jsonl").read_text(encoding="utf-8")
    assert "Işık çöğür şu." in satir
    assert str(tmp_path) not in satir
    assert not list(tmp_path.glob("*.yarim"))


def test_ozel_sozluk(tmp_path):
    _ses(tmp_path / "a.wav", yazi="NVIDIA geldi.")
    (kayit,) = build_manifest(tmp_path, custom_dict={"Nvidia": "envidya"})
    assert kayit.text == "NVIDIA geldi."
    assert kayit.normalized == "envidya geldi."


def test_elle_duzeltilen_model_yazisi(tmp_path):
    _ses(tmp_path / "a.wav", yazi="Yanlış yazı.")
    _ses(tmp_path / "b.wav", yazi="Doğru yazı.")
    build_manifest(tmp_path, model_texts={"a": "Yanlış yazı.", "b": "Doğru yazı."})
    (tmp_path / "a.txt").write_text("Düzeltilmiş yazı.", encoding="utf-8")
    kaynaklar = {k.id: k.text_source for k in build_manifest(tmp_path)}
    assert kaynaklar == {"a": "user", "b": "model"}


def test_yarim_kalan_defter_yeniden_kurulur(tmp_path):
    _ses(tmp_path / "a.wav", yazi="Merhaba.")
    build_manifest(tmp_path)
    defter = tmp_path / "manifest.jsonl"
    defter.write_text(defter.read_text(encoding="utf-8")[:40], encoding="utf-8")
    with pytest.raises(ValueError, match="manifest.jsonl, 1. satır"):
        read_manifest(tmp_path)
    assert build_manifest(tmp_path) == read_manifest(tmp_path)


def test_taninmayan_alan_okumayi_bozmaz(tmp_path):
    _ses(tmp_path / "a.wav", yazi="Merhaba.")
    (kayit,) = build_manifest(tmp_path)
    defter = tmp_path / "manifest.jsonl"
    veri = {**json.loads(defter.read_text(encoding="utf-8")), "puan": 3}
    defter.write_text(json.dumps(veri), encoding="utf-8")
    assert read_manifest(tmp_path) == [kayit]


def test_hatalar_nedenini_soyler(tmp_path):
    with pytest.raises(FileNotFoundError, match="yok: klasör bulunamadı"):
        build_manifest(tmp_path / "yok")
    with pytest.raises(ValueError, match="WAV dosyası yok"):
        build_manifest(tmp_path)
    with pytest.raises(FileNotFoundError, match="kayıt defteri yok"):
        read_manifest(tmp_path)

    _ses(tmp_path / "a.wav")
    (tmp_path / "a.txt").write_bytes("Işık".encode("cp1254"))
    with pytest.raises(ValueError, match="a.txt: yazı UTF-8 değil"):
        build_manifest(tmp_path)
    (tmp_path / "a.txt").unlink()

    (tmp_path / "a.wav").write_bytes(b"bozuk")
    with pytest.raises(ValueError, match="a.wav: WAV olarak okunamadı") as hata:
        build_manifest(tmp_path)
    assert str(tmp_path) not in str(hata.value)


def test_ses_paketi_yuklenmez():
    kod = "import sys, prengine.manifest; print('numpy' in sys.modules or 'av' in sys.modules)"
    sonuc = subprocess.run([sys.executable, "-c", kod], capture_output=True, text=True, check=True)
    assert sonuc.stdout.strip() == "False"
