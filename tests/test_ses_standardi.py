"""Kayıtları tek biçime getirme. Sesler testte üretilir."""

from __future__ import annotations

import math
import wave
from fractions import Fraction

import av
import numpy as np
import pytest

from prengine.audio import Audio, measure_loudness, save_wav, standardize_audio


def _ton(saniye: float, hiz: int, genlik: float = 0.1, frekans: float = 440) -> np.ndarray:
    return genlik * np.sin(2 * np.pi * frekans * np.arange(round(saniye * hiz)) / hiz)


def _wav(yol, hiz: int, *kanallar: np.ndarray):
    veri = np.rint(np.stack(kanallar, axis=1) * 32767).astype("<i2")
    with wave.open(str(yol), "wb") as f:
        f.setnchannels(len(kanallar))
        f.setsampwidth(2)
        f.setframerate(hiz)
        f.writeframes(veri.tobytes())
    return yol


def _tepe(ses: Audio) -> float:
    return float(np.abs(ses.samples).max())


@pytest.mark.parametrize("hedef", [16000, 22050, 24000])
def test_stereo_kayit(tmp_path, hedef):
    x = _ton(2, 44100)
    ses = standardize_audio(_wav(tmp_path / "kayıt 1.wav", 44100, x, x * 0.5), hedef)
    assert ses.samples.dtype == np.float32 and ses.samples.ndim == 1
    assert ses.sample_rate == hedef
    assert ses.source == "kayıt 1.wav"
    assert ses.duration == pytest.approx(2, abs=0.01)
    assert measure_loudness(ses.samples, hedef) == pytest.approx(-23, abs=0.1)


def test_standart_olcum_degeri():
    # BS.1770: tam ölçekli 997 Hz ton tek kanalda -3,01 LUFS verir
    for hiz in (16000, 24000, 48000):
        assert measure_loudness(_ton(3, hiz, 1, 997), hiz) == pytest.approx(-3.01, abs=0.05)


def test_sessiz_aralar_seviyeyi_dusurmez():
    x = _ton(5, 24000)
    aralikli = np.concatenate([x, np.zeros(24000 * 20), x])
    fark = measure_loudness(aralikli, 24000) - measure_loudness(x, 24000)
    assert abs(fark) < 0.3


@pytest.mark.parametrize("bicim", ["mp3", "flac"])
def test_sikistirilmis_dosya(tmp_path, bicim):
    yol = tmp_path / f"a.{bicim}"
    veri = np.rint(_ton(2, 44100) * 32767).astype(np.int16)[None]
    with av.open(str(yol), "w") as dosya:
        akis = dosya.add_stream(bicim, rate=44100, layout="mono")
        kare = av.AudioFrame.from_ndarray(veri, format="s16", layout="mono")
        kare.sample_rate = 44100
        kare.time_base = Fraction(1, 44100)
        kare.pts = 0
        dosya.mux(akis.encode(kare))
        dosya.mux(akis.encode(None))
    ses = standardize_audio(yol)
    assert ses.duration == pytest.approx(2, abs=0.1)
    assert measure_loudness(ses.samples, 24000) == pytest.approx(-23, abs=0.1)


def test_ani_ses_yalniz_kendi_yerinde_kisilir(tmp_path):
    x = _ton(4, 24000, 0.02)
    duz = standardize_audio(_wav(tmp_path / "duz.wav", 24000, x))
    x[48000:48020] = 0.9
    ses = standardize_audio(_wav(tmp_path / "tik.wav", 24000, x))
    assert _tepe(ses) <= 10 ** (-1 / 20) + 1e-6
    oran = np.abs(ses.samples[:24000]).max() / np.abs(duz.samples[:24000]).max()
    assert oran > 0.7


def test_kisa_kayit(tmp_path):
    ses = standardize_audio(_wav(tmp_path / "kisa.wav", 24000, _ton(0.2, 24000)))
    assert measure_loudness(ses.samples, 24000) == pytest.approx(-23, abs=0.1)


def test_sessiz_kayit(tmp_path, caplog):
    ses = standardize_audio(_wav(tmp_path / "bos.wav", 24000, np.zeros(24000)))
    assert _tepe(ses) == 0
    assert "sessiz" in caplog.text


def test_ters_fazli_kanallar(tmp_path, caplog):
    x = _ton(1, 24000)
    ses = standardize_audio(_wav(tmp_path / "ters.wav", 24000, x, -x))
    assert measure_loudness(ses.samples, 24000) == pytest.approx(-23, abs=0.1)
    assert "ters faz" in caplog.text


def test_dusuk_hizda_uyarir(tmp_path, caplog):
    ses = standardize_audio(_wav(tmp_path / "telefon.wav", 8000, _ton(1, 8000)), 24000)
    assert ses.sample_rate == 24000
    assert "8000 Hz" in caplog.text


@pytest.mark.parametrize(
    "icerik, neden",
    [(b"", "0 bayt"), (b"merhaba", "FFmpeg"), (bytes(range(256)) * 20, "FFmpeg")],
)
def test_okunamayan_dosya_nedenini_yazar(tmp_path, icerik, neden):
    yol = tmp_path / "bozuk.wav"
    yol.write_bytes(icerik)
    with pytest.raises(ValueError, match="bozuk.wav") as hata:
        standardize_audio(yol)
    assert neden in str(hata.value)
    assert str(tmp_path) not in str(hata.value)


def test_klasor_verilirse(tmp_path):
    with pytest.raises(ValueError, match="klasör"):
        standardize_audio(tmp_path)


def test_olmayan_dosya(tmp_path):
    with pytest.raises(FileNotFoundError, match="yok.wav") as hata:
        standardize_audio(tmp_path / "yok.wav")
    assert str(tmp_path) not in str(hata.value)


@pytest.mark.parametrize(
    "ayar",
    [{"sample_rate": 0}, {"loudness": 3.0}, {"loudness": math.nan}, {"peak": 1.0}],
)
def test_gecersiz_ayar(tmp_path, ayar):
    yol = _wav(tmp_path / "a.wav", 24000, _ton(1, 24000))
    with pytest.raises(ValueError, match=next(iter(ayar))):
        standardize_audio(yol, **ayar)


def test_save_wav(tmp_path):
    ses = Audio(np.array([0, 0.5, -0.5, 1, -1], dtype=np.float32), 22050)
    save_wav(ses, tmp_path / "cikti.wav")
    with wave.open(str(tmp_path / "cikti.wav")) as f:
        assert (f.getnchannels(), f.getsampwidth(), f.getframerate()) == (1, 2, 22050)
        assert np.frombuffer(f.readframes(9), "<i2").tolist() == [0, 16384, -16384, 32767, -32767]
