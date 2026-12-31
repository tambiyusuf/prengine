"""Yazısı sese uymayan parçaları bulan denetim. Ses paketi ya da model gerekmez."""

from __future__ import annotations

import csv
import subprocess
import sys
import wave
from pathlib import Path

import pytest

from prengine.manifest import Record, build_manifest
from prengine.quality import Limits, check_records, check_text, read_decisions, review

VERI = Path(__file__).parent / "veri" / "kalite.tsv"


def _satirlar():
    with VERI.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


@pytest.mark.parametrize("satir", _satirlar(), ids=lambda s: s["yazi"][:30] or "bos")
def test_kalite_tsv(satir):
    nedenler = check_text(satir["yazi"], float(satir["sure"]))
    if satir["neden"]:
        assert any(satir["neden"] in n for n in nedenler), nedenler
    else:
        assert nedenler == ()


def test_kullanicinin_yazdigi_kalip_supheli_degil():
    yazi = "İzlediğiniz için teşekkür ederim."
    assert check_text(yazi, 2.5)
    assert check_text(yazi, 2.5, from_model=False) == ()


def test_sayi_okundugu_gibi_olculur():
    # yazıda 6 rakam, okunuşta 50 harften uzun
    assert check_text("1923 1938", 5.0) == ()


def test_sinirlar_degistirilebilir():
    yazi = "Bugün hava çok güzel."
    assert check_text(yazi, 2.0) == ()
    assert "uzun" in check_text(yazi, 2.0, limits=Limits(max_letters_per_sec=5))[0]
    with pytest.raises(ValueError, match="süre 0"):
        check_text(yazi, 0)


def _ses(yol, saniye, yazi):
    with wave.open(str(yol), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(8000)
        f.writeframes(b"\0\0" * round(saniye * 8000))
    if yazi:
        yol.with_suffix(".txt").write_text(yazi, encoding="utf-8")


@pytest.fixture
def klasor(tmp_path):
    _ses(tmp_path / "p_0001.wav", 2.0, "Bugün hava çok güzel.")
    _ses(tmp_path / "p_0002.wav", 4.0, "Olur mu? Olur mu? Olur mu? Olur mu? Olur mu?")
    _ses(tmp_path / "p_0003.wav", 3.0, "")
    return tmp_path


def _karar(klasor, **kararlar):
    yol = klasor / "kontrol.tsv"
    satirlar = [s.split("\t") for s in yol.read_text(encoding="utf-8").splitlines()]
    for s in satirlar[1:]:
        s[1] = kararlar.get(s[0], s[1])
    yol.write_text("".join("\t".join(s) + "\n" for s in satirlar), encoding="utf-8")


def test_supheliler_listelenir_dosyalar_durur(klasor):
    once = sorted(p.name for p in klasor.iterdir())
    denetim = review(klasor, build_manifest(klasor))
    assert [d.usable for d in denetim] == [True, False, False]
    assert sorted(p.name for p in klasor.iterdir()) == sorted(
        [*once, "kontrol.tsv", "manifest.jsonl"]
    )
    satirlar = (klasor / "kontrol.tsv").read_text(encoding="utf-8").splitlines()
    assert satirlar[0] == "id\tkarar\tneden\tsure\tyazi"
    assert [s.split("\t")[0] for s in satirlar[1:]] == ["p_0002", "p_0003"]


def test_karar_korunur_yazi_degisince_duser(klasor):
    review(klasor, build_manifest(klasor))
    _karar(klasor, p_0002="Tut", p_0003="at")
    denetim = review(klasor, build_manifest(klasor))
    assert [(d.decision, d.usable) for d in denetim] == [
        ("", True), ("tut", True), ("at", False),
    ]
    assert set(read_decisions(klasor)) == {"p_0002", "p_0003"}
    (klasor / "p_0002.txt").write_text("Olur mu? Olur mu? Olur mu? Olur mu?", encoding="utf-8")
    denetim = review(klasor, build_manifest(klasor))
    assert (denetim[1].decision, denetim[1].usable) == ("", False)


def test_bozuk_kontrol_dosyasi_ezilmez(klasor):
    review(klasor, build_manifest(klasor))
    _karar(klasor, p_0002="belki")
    once = (klasor / "kontrol.tsv").read_bytes()
    with pytest.raises(ValueError, match='kontrol.tsv, 2. satır: karar "belki"'):
        review(klasor, build_manifest(klasor))
    assert (klasor / "kontrol.tsv").read_bytes() == once
    (klasor / "kontrol.tsv").write_text("id\tkarar\nx\ttut\n", encoding="utf-8")
    with pytest.raises(ValueError, match="2. satır: sütunlar eksik"):
        read_decisions(klasor)


def test_yazidaki_tirnak_bozulmaz(klasor):
    (klasor / "p_0002.txt").write_text('"Gel" gel gel gel gel gel "dedi.', encoding="utf-8")
    review(klasor, build_manifest(klasor))
    _karar(klasor, p_0002="tut")
    assert review(klasor, build_manifest(klasor))[1].decision == "tut"


def test_kayit_kaynagi_dikkate_alinir():
    ortak = dict(audio="a.wav", duration=2.5, speaker="s", text="İzlediğiniz için teşekkürler.")
    model, elle = check_records(
        [Record(id="a", text_source="model", **ortak), Record(id="b", text_source="user", **ortak)]
    )
    assert model.reasons and not elle.reasons


def test_konusmacinin_kendi_hizina_gore():
    yazi = "Bugün hava çok güzel, dışarı çıkıp uzun uzun yürüdük."

    def kayit(no, metin, kisi="ali"):
        return Record(id=str(no), audio="a.wav", duration=4.0, speaker=kisi, text=metin)
    yarim = "Bugün hava çok güzel, dışarı."
    assert not check_records([kayit(0, yarim)])[0].reasons
    denetim = check_records([*(kayit(i, yazi) for i in range(20)), kayit(20, yarim)])
    assert not any(d.reasons for d in denetim[:20])
    assert "sese göre kısa" in denetim[20].reasons[0]
    # başka konuşmacının hızı etkilemez
    ayri = [*(kayit(i, yazi) for i in range(20)), kayit(20, yarim, "veli")]
    assert not check_records(ayri)[20].reasons


def _komut(*arg):
    return subprocess.run(
        [sys.executable, "-m", "prengine.cli", *map(str, arg)],
        capture_output=True, text=True, encoding="utf-8",
    )


def test_check_komutu(klasor):
    sonuc = _komut("check", klasor)
    assert sonuc.returncode == 0, sonuc.stderr
    satirlar = sonuc.stdout.splitlines()
    assert satirlar[0].startswith('p_0002 (4,0 sn): "olur mu" art arda 5 kez')
    assert satirlar[1] == "p_0003 (3,0 sn): yazı yok"
    assert satirlar[2].endswith(": 3 parça; 2 şüpheli, 1 kullanılabilir")
    assert "Hiçbir şey silinmedi" in satirlar[3]
    _karar(klasor, p_0002="tut", p_0003="at")
    sonuc = _komut("check", klasor)
    assert sonuc.stdout.splitlines() == [
        f"{klasor.name}: 3 parça; 0 şüpheli, 1 atılacak, 2 kullanılabilir"
    ]


def test_check_komutu_hatalari(klasor, tmp_path):
    sonuc = _komut("check", tmp_path / "yok")
    assert (sonuc.returncode, sonuc.stdout) == (2, "")
    assert "yok: klasör bulunamadı" in sonuc.stderr
    _komut("check", klasor)
    _karar(klasor, p_0002="belki")
    sonuc = _komut("check", klasor)
    assert sonuc.returncode == 2
    assert "belki" in sonuc.stderr and "Traceback" not in sonuc.stderr
    assert str(tmp_path) not in sonuc.stderr
