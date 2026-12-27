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