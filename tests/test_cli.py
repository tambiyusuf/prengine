"""Görev 09: komut satırı."""

from __future__ import annotations

import subprocess
import sys
import wave

import numpy as np


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "prengine.cli", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_cli_version():
    sonuc = _run("--version")
    assert sonuc.returncode == 0
    assert "prengine" in sonuc.stdout


def test_cli_ipa_ornek():
    sonuc = _run("ipa", "masa")
    assert sonuc.returncode == 0
    assert "ˈ" in sonuc.stdout


def test_cli_hatali_profil():
    sonuc = _run("prepare", "deneme", "--profile", "yok-boyle")
    assert sonuc.returncode == 2
    assert sonuc.stderr.strip()


def test_cli_sozluk(tmp_path):
    yol = tmp_path / "sozluk.tsv"
    yol.write_text("Nvidia\tenvidya\n", encoding="utf-8")
    sonuc = _run("normalize", "NVIDIA'nın", "--dict", str(yol))
    assert sonuc.returncode == 0
    assert sonuc.stdout.strip() == "envidya'nın"


def test_cli_sozluk_sekme_yok(tmp_path):
    yol = tmp_path / "bad.tsv"
    yol.write_text("sekme yok\n", encoding="utf-8")
    sonuc = _run("normalize", "a", "--dict", str(yol))
    assert sonuc.returncode == 2
    assert "satır 1" in sonuc.stderr


def test_cli_strict():
    sonuc = _run("prepare", "🙂", "--profile", "kokoro", "--strict")
    assert sonuc.returncode == 2
    assert "konum" in sonuc.stderr


def test_cli_chunk():
    metin = "Dr. Ali geldi. 5. Cadde'de durdu. Sonra gitti."
    sonuc = _run("chunk", metin, "--max-chars", "40")
    assert sonuc.returncode == 0
    parcalar = [s for s in sonuc.stdout.splitlines() if s]
    assert len(parcalar) >= 2
    assert all(len(p) <= 40 for p in parcalar)


def _cli_wav(yol, hiz: int, saniye: float = 1.0):
    x = 0.1 * np.sin(2 * np.pi * 440 * np.arange(round(saniye * hiz)) / hiz)
    veri = np.rint(x[:, None] * 32767).astype("<i2")
    with wave.open(str(yol), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(hiz)
        f.writeframes(veri.tobytes())
    return yol


def test_cli_standardize_basarili(tmp_path):
    girdi = _cli_wav(tmp_path / "kaynak.wav", 44100)
    cikti = tmp_path / "cikti.wav"
    sonuc = _run("standardize", str(girdi), str(cikti))
    assert sonuc.returncode == 0
    assert sonuc.stdout.strip() == "cikti.wav: 1,0 sn, 24000 Hz"
    assert cikti.is_file()


def test_cli_standardize_ayni_dosya(tmp_path):
    yol = _cli_wav(tmp_path / "tek.wav", 24000)
    sonuc = _run("standardize", str(yol), str(yol))
    assert sonuc.returncode == 2
    assert "tek.wav" in sonuc.stderr
    assert "aynı dosya" in sonuc.stderr


def test_cli_standardize_olmayan_dosya(tmp_path):
    sonuc = _run("standardize", str(tmp_path / "yok.wav"), str(tmp_path / "c.wav"))
    assert sonuc.returncode == 2
    assert "yok.wav" in sonuc.stderr
    assert "bulunamadı" in sonuc.stderr


def test_cli_standardize_olmayan_cikti_klasoru(tmp_path):
    girdi = _cli_wav(tmp_path / "a.wav", 24000)
    sonuc = _run("standardize", str(girdi), str(tmp_path / "yok" / "c.wav"))
    assert sonuc.returncode == 2
    assert "c.wav" in sonuc.stderr
    assert "klasörü" in sonuc.stderr