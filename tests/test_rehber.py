"""Yapay zekâ rehberindeki örnekler, komutlar ve adlar kütüphaneyle aynı mı?"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

import pytest

import prengine

KOK = Path(__file__).parents[1]
REHBER = Path(prengine.__file__).parent / ".agents/skills/prengine/SKILL.md"
METIN = REHBER.read_text(encoding="utf-8")


def _bloklar(dil):
    return re.findall(rf"```{dil}\n(.*?)```", METIN, re.S)


def _komut(*args):
    return subprocess.run(
        [sys.executable, "-m", "prengine.cli", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        stdin=subprocess.DEVNULL,
        check=False,
    )


def test_python_ornekleri():
    pytest.importorskip("av")
    ortam: dict = {}
    denenen = 0
    for blok in _bloklar("python"):
        satirlar = blok.splitlines()
        for dugum in ast.parse(blok).body:
            kod = ast.get_source_segment(blok, dugum)
            if not isinstance(dugum, ast.Expr):
                exec(kod, ortam)
                continue
            sonuc = satirlar[dugum.end_lineno]
            assert sonuc.startswith("# "), f"sonucu yazılmamış örnek: {kod}"
            assert eval(kod, ortam) == ast.literal_eval(sonuc[2:]), kod
            denenen += 1
    assert denenen >= 8


def test_komut_ciktilari():
    ornekler = re.findall(r'^prengine (\w+) "(.+?)"(.*)\n# (.+)$', METIN, re.M)
    assert len(ornekler) == 3
    for komut, metin, secenek, beklenen in ornekler:
        sonuc = _komut(komut, metin, *secenek.split())
        assert (sonuc.returncode, sonuc.stdout.strip()) == (0, beklenen)


def test_komut_ve_secenekler_var():
    satirlar = re.findall(r"^prengine (\w+)(.*)$", "\n".join(_bloklar("bash")), re.M)
    satirlar += re.findall(r"`prengine (\w+)([^`]*)`", METIN)
    yardim = {komut: _komut(komut, "--help") for komut, _ in satirlar}
    for komut, gerisi in satirlar:
        assert yardim[komut].returncode == 0, komut
        for secenek in re.findall(r"--[a-z-]+", gerisi):
            assert secenek in yardim[komut].stdout, f"{komut} {secenek}"


def test_profil_tablosu():
    satirlar = re.findall(r"^\| `(\w+)` \| (IPA|yazı) \| (evet|hayır) \| (\d+) \|$", METIN, re.M)
    assert sorted(s[0] for s in satirlar) == sorted(prengine.list_profiles())
    for ad, cikti, vurgu, hiz in satirlar:
        profil = prengine.get_profile(ad)
        assert (profil.input == "phoneme") == (cikti == "IPA")
        assert profil.stress == (vurgu == "evet")
        assert profil.sample_rate == int(hiz)


def test_baslik_alanlari():
    baslik = METIN.split("---\n")[1]
    ad = re.search(r"^name: (.+)$", baslik, re.M)[1]
    aciklama = re.search(r"^description: >-\n((?:  .+\n)+)", baslik, re.M)[1]
    assert ad == REHBER.parent.name
    # biçimin sınırı 1024 harf
    assert len(" ".join(aciklama.split())) <= 1024


def test_baglantilar_var_olan_dosyalara_gider():
    onek = "https://raw.githubusercontent.com/tambiyusuf/prengine/main/"
    for ad in ("llms.txt", "README.md", "pyproject.toml"):
        yollar = re.findall(re.escape(onek) + r"([\w./-]+)", (KOK / ad).read_text(encoding="utf-8"))
        assert yollar, ad
        for yol in yollar:
            assert (KOK / yol).is_file(), f"{ad}: {yol}"
