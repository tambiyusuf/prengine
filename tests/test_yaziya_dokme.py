"""Kullanıcının verdiği modeli tanıma ve yükleme. Model indirilmez, sahte dosyalar kullanılır."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import numpy as np
import pytest

from prengine.audio import Audio, load_transcriber


def _model(klasor, on_ek="base-", ek=".int8", parcalar=("encoder", "decoder")):
    klasor.mkdir(parents=True, exist_ok=True)
    for parca in parcalar:
        (klasor / f"{on_ek}{parca}{ek}.onnx").touch()
    (klasor / f"{on_ek}tokens.txt").touch()
    return klasor


class _Akis:
    def __init__(self):
        self.ayarlar = {}
        self.result = SimpleNamespace(text=" Merhaba  dünya. ")

    def set_option(self, ad, deger):
        self.ayarlar[ad] = deger

    def accept_waveform(self, hiz, ornekler):
        self.ses = (hiz, len(ornekler))


@pytest.fixture
def sherpa(monkeypatch):
    """Hangi modelin hangi dosyalarla yüklendiğini not eden sahte paket."""
    kayit = SimpleNamespace(tur=None, dosyalar=None, akis=None)

    class Taniyici:
        def create_stream(self):
            kayit.akis = _Akis()
            return kayit.akis

        def decode_stream(self, akis):
            pass

    def kur(tur):
        def yukle(**ayar):
            kayit.tur = tur
            kayit.ayar = ayar
            kayit.dosyalar = [
                ayar[p].replace("\\", "/").rsplit("/", 1)[-1]
                for p in ("encoder", "decoder", "joiner", "tokens")
                if p in ayar
            ]
            return Taniyici()

        return yukle

    sahte = SimpleNamespace(
        OfflineRecognizer=SimpleNamespace(
            from_whisper=kur("whisper"), from_transducer=kur("transducer")
        )
    )
    monkeypatch.setitem(sys.modules, "sherpa_onnx", sahte)
    return kayit


@pytest.mark.parametrize("boy", ["tiny", "base", "small", "medium", "large-v3", "turbo"])
def test_her_whisper_boyu(tmp_path, sherpa, boy):
    load_transcriber(_model(tmp_path / boy, f"{boy}-"), threads=2)
    assert sherpa.tur == "whisper"
    assert sherpa.dosyalar == [
        f"{boy}-encoder.int8.onnx",
        f"{boy}-decoder.int8.onnx",
        f"{boy}-tokens.txt",
    ]
    assert (sherpa.ayar["language"], sherpa.ayar["num_threads"]) == ("tr", 2)


def test_kucultulmemis_model(tmp_path, sherpa):
    klasor = _model(tmp_path / "m", ek="")
    load_transcriber(klasor)
    assert sherpa.dosyalar[0] == "base-encoder.onnx"
    _model(klasor)
    load_transcriber(klasor)
    assert sherpa.dosyalar[0] == "base-encoder.int8.onnx"


def test_ust_klasor_ya_da_encoder_verilebilir(tmp_path, sherpa):
    ic = _model(tmp_path / "indirilen" / "sherpa-onnx-whisper-base")
    load_transcriber(tmp_path / "indirilen")
    assert sherpa.tur == "whisper"
    sherpa.tur = None
    load_transcriber(ic / "base-encoder.int8.onnx")
    assert sherpa.tur == "whisper"


def test_nemo_modeli(tmp_path, sherpa):
    load_transcriber(_model(tmp_path / "n", "", parcalar=("encoder", "decoder", "joiner")))
    assert sherpa.tur == "transducer"
    assert "joiner.int8.onnx" in sherpa.dosyalar


def test_ayni_klasorde_iki_model(tmp_path, sherpa):
    klasor = _model(tmp_path / "m", "large-")
    _model(klasor, "large-v3-")
    with pytest.raises(ValueError, match="birden çok model"):
        load_transcriber(klasor)
    load_transcriber(klasor / "large-v3-encoder.int8.onnx")
    assert sherpa.dosyalar[1] == "large-v3-decoder.int8.onnx"


def test_yaziya_dokme(tmp_path, sherpa):
    dok = load_transcriber(_model(tmp_path / "m"))
    assert dok(Audio(np.zeros(16000, dtype=np.float32), 16000)) == "Merhaba dünya."
    assert sherpa.akis.ses == (16000, 16000)
    assert int(sherpa.akis.ayarlar["max_tokens_per_second"]) >= 20
    with pytest.raises(ValueError, match="uzun.wav: 31 sn sürüyor"):
        dok(Audio(np.zeros(31 * 16000, dtype=np.float32), 16000, "uzun.wav"))


def test_modele_16000_hz_gider(tmp_path, sherpa):
    pytest.importorskip("av")
    dok = load_transcriber(_model(tmp_path / "m"))
    dok(Audio(np.zeros(24000, dtype=np.float32), 24000))
    hiz, sayi = sherpa.akis.ses
    assert hiz == 16000
    assert abs(sayi - 16000) <= 32


@pytest.mark.parametrize(
    "dosya, neden",
    [
        ("model.bin", "faster-whisper"),
        ("medium.pt", "PyTorch"),
        ("model.safetensors", "Transformers"),
        ("ggml-base.bin", "whisper.cpp"),
        ("notlar.txt", "encoder dosyası"),
    ],
)
def test_baska_bicimdeki_klasor(tmp_path, dosya, neden):
    klasor = tmp_path / "modelim"
    klasor.mkdir()
    (klasor / dosya).touch()
    with pytest.raises(ValueError, match=neden) as hata:
        load_transcriber(klasor)
    assert "modelim" in str(hata.value) and "github.com/k2-fsa" in str(hata.value)
    assert str(tmp_path) not in str(hata.value)


@pytest.mark.parametrize(
    "dosya, neden",
    [
        ("large-v3.pt", "PyTorch"),
        ("sherpa-onnx-whisper-base.tar.bz2", "Önce açın"),
        ("ggml-base.bin", "whisper.cpp"),
        ("model.bin", "faster-whisper"),
        ("model.xyz", "tanınmayan"),
    ],
)
def test_baska_bicimdeki_dosya(tmp_path, dosya, neden):
    (tmp_path / dosya).touch()
    with pytest.raises(ValueError, match=neden) as hata:
        load_transcriber(tmp_path / dosya)
    assert dosya in str(hata.value) and str(tmp_path) not in str(hata.value)


def test_eksik_ya_da_ingilizce_model(tmp_path):
    with pytest.raises(FileNotFoundError, match="yok: model bulunamadı"):
        load_transcriber(tmp_path / "yok")
    klasor = _model(tmp_path / "m", parcalar=("encoder",))
    (klasor / "base-tokens.txt").unlink()
    with pytest.raises(ValueError, match="base-decoder.onnx, base-tokens.txt dosyası yok"):
        load_transcriber(klasor)
    with pytest.raises(ValueError, match="yalnız İngilizce"):
        load_transcriber(_model(tmp_path / "en", "base.en-"))
    with pytest.raises(ValueError, match="threads 0"):
        load_transcriber(klasor, threads=0)


def test_bozuk_model_yolu_yazmaz(tmp_path, monkeypatch):
    def yukle(**ayar):
        raise RuntimeError(f"Load model from {ayar['encoder']} failed")

    sahte = SimpleNamespace(OfflineRecognizer=SimpleNamespace(from_whisper=yukle))
    monkeypatch.setitem(sys.modules, "sherpa_onnx", sahte)
    with pytest.raises(ValueError, match="m: model dosyaları bulundu ama yüklenemedi") as hata:
        load_transcriber(_model(tmp_path / "m"))
    assert str(tmp_path) not in str(hata.value)


def test_paket_kurulu_degilse(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "sherpa_onnx", None)
    with pytest.raises(ImportError, match=r"prengine\[stt\]"):
        load_transcriber(_model(tmp_path / "m"))
