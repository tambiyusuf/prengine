"""Görev 09: komut satırı."""

from __future__ import annotations

import subprocess
import sys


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