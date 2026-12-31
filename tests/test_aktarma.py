"""Dışa aktarma: her biçimin dosyaları ve hangi parçaların alındığı."""

from __future__ import annotations

import csv
import json
import subprocess
import sys
import wave

import pytest

from prengine.export import Item, export_dataset, list_formats, split_validation
from prengine.profiles import get_profile, list_profiles


def _ses(yol, yazi, hiz=24000, saniye=2.0):
    yol.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(yol), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(hiz)
        f.writeframes(b"\1\0" * round(saniye * hiz))
    yol.with_suffix(".txt").write_text(yazi, encoding="utf-8")


def _hiz(yol):
    with wave.open(str(yol), "rb") as f:
        return f.getframerate()


def _satirlar(yol):
    return yol.read_text(encoding="utf-8").splitlines()


@pytest.fixture
def klasor(tmp_path):
    kok = tmp_path / "parcalar"
    _ses(kok / "a_0001.wav", "Bugün 3 elma aldık.")
    _ses(kok / "b_0001.wav", "Yarın | sabah geliriz.")
    return kok


@pytest.fixture
def iki_kisi(tmp_path):
    kok = tmp_path / "parcalar"
    _ses(kok / "veli" / "a_0001.wav", "Bugün 3 elma aldık.")
    _ses(kok / "ayşe" / "b_0001.wav", "Yarın sabah geliriz.")
    return kok


def test_her_profilin_bicimi_var():
    assert {get_profile(p).export_format for p in list_profiles()} <= set(list_formats())


def test_styletts2(klasor, tmp_path):
    sonuc = export_dataset(klasor, tmp_path / "cikti", "kokoro")
    satirlar = [
        s.split("|")
        for ad in ("train_list.txt", "val_list.txt")
        for s in _satirlar(sonuc.folder / ad)
    ]
    assert sorted(satirlar) == [
        ["wavs/a_0001.wav", "ˈbuɟyn ˈyʧ elˈma alˈdɯk.", "0"],
        ["wavs/b_0001.wav", "ˈjaɾɯn saˈbah ɟeˈliɾiz.", "0"],
    ]
    assert (len(sonuc.train), len(sonuc.validation)) == (1, 1)
    assert _hiz(sonuc.folder / "wavs" / "a_0001.wav") == 24000


def test_styletts2_konusmaci_numarasi(iki_kisi, tmp_path):
    sonuc = export_dataset(iki_kisi, tmp_path / "cikti", "styletts2")
    satirlar = _satirlar(sonuc.folder / "train_list.txt") + _satirlar(
        sonuc.folder / "val_list.txt"
    )
    assert {s.split("|")[0]: s.split("|")[2] for s in satirlar} == {
        "wavs/ayşe/b_0001.wav": "0",
        "wavs/veli/a_0001.wav": "1",
    }
    profil = json.loads((sonuc.folder / "profile.json").read_text(encoding="utf-8"))
    assert profil["speakers"] == {"ayşe": 0, "veli": 1}
    assert (profil["profile"], profil["sample_rate"]) == ("styletts2", 24000)


def test_piper(klasor, iki_kisi, tmp_path):
    pytest.importorskip("av")
    # iki_kisi aynı klasöre iki konuşmacı daha ekledi
    sonuc = export_dataset(iki_kisi, tmp_path / "cok", "piper")
    with (sonuc.folder / "metadata.csv").open(encoding="utf-8", newline="") as f:
        satirlar = list(csv.reader(f, delimiter="|"))
    assert {s[1] for s in satirlar} == {"speaker_0", "ayşe", "veli"}
    assert all(len(s) == 3 and (sonuc.folder / s[0]).is_file() for s in satirlar)
    assert _hiz(sonuc.folder / satirlar[0][0]) == 22050
    profil = json.loads((sonuc.folder / "profile.json").read_text(encoding="utf-8"))
    assert profil["speakers"] == ["ayşe", "speaker_0", "veli"]


def test_piper_tek_konusmaci(klasor, tmp_path):
    sonuc = export_dataset(klasor, tmp_path / "cikti", "kokoro", format="piper")
    assert all(len(s.split("|")) == 2 for s in _satirlar(sonuc.folder / "metadata.csv"))


def test_f5tts_tam_yol_ister(klasor, tmp_path):
    sonuc = export_dataset(klasor, tmp_path / "cikti", "f5tts")
    baslik, *satirlar = _satirlar(sonuc.folder / "metadata.csv")
    assert baslik == "audio_file|text"
    yollar = dict(s.split("|") for s in satirlar)
    tam = (tmp_path / "cikti" / "wavs" / "a_0001.wav").resolve().as_posix()
    assert yollar[tam] == "Bugün üç elma aldık."


def test_tam_yol_yalniz_f5ttsde(klasor, tmp_path):
    for bicim in set(list_formats()) - {"f5tts"}:
        sonuc = export_dataset(klasor, tmp_path / bicim, "kokoro", format=bicim)
        for dosya in sonuc.folder.rglob("*"):
            if dosya.is_file() and dosya.suffix != ".wav":
                assert str(tmp_path) not in dosya.read_text(encoding="utf-8")


def test_coqui(iki_kisi, tmp_path):
    sonuc = export_dataset(iki_kisi, tmp_path / "cikti", "f5tts", format="coqui")
    satirlar = []
    for ad in ("metadata_train.csv", "metadata_eval.csv"):
        baslik, *geri = _satirlar(sonuc.folder / ad)
        assert baslik == "audio_file|text|speaker_name"
        satirlar += geri
    assert "wavs/veli/a_0001.wav|Bugün üç elma aldık.|veli" in satirlar


def test_huggingface(iki_kisi, tmp_path):
    sonuc = export_dataset(iki_kisi, tmp_path / "cikti", "kokoro", format="huggingface")
    adlar = set()
    for bolum in ("train", "validation"):
        for satir in _satirlar(sonuc.folder / bolum / "metadata.jsonl"):
            kayit = json.loads(satir)
            assert (sonuc.folder / bolum / kayit["file_name"]).is_file()
            adlar.add(kayit["speaker"])
    assert adlar == {"ayşe", "veli"}
    assert not (sonuc.folder / "wavs").exists()


def test_supheli_alinmaz_karar_gecerli(klasor, tmp_path):
    from prengine.manifest import build_manifest
    from prengine.quality import review

    tekrar = "Olur mu? Olur mu? Olur mu? Olur mu?"
    _ses(klasor / "c_0001.wav", tekrar)
    _ses(klasor / "d_0001.wav", tekrar)
    review(klasor, build_manifest(klasor))
    yol = klasor / "kontrol.tsv"
    satirlar = [s.split("\t") for s in _satirlar(yol)]
    for s in satirlar:
        if s[0] == "d_0001":
            s[1] = "tut"
    yol.write_text("".join("\t".join(s) + "\n" for s in satirlar), encoding="utf-8")
    sonuc = export_dataset(klasor, tmp_path / "cikti", "kokoro")
    assert [ad for ad, _ in sonuc.skipped] == ["c_0001"]
    assert "art arda" in sonuc.skipped[0][1]
    assert not (sonuc.folder / "wavs" / "c_0001.wav").exists()
    assert (sonuc.folder / "wavs" / "d_0001.wav").exists()


def _parca(ad):
    return Item(ad, f"wavs/{ad}.wav", 2.0, "speaker_0", "a", "a", "a")


def test_ayni_kayit_iki_tarafa_dagilmaz():
    parcalar = [_parca(f"k{k}_{n:04d}") for k in range(40) for n in range(1, 6)]
    egitim, dogrulama = split_validation(parcalar)
    assert len(dogrulama) == 10 and len(egitim) == 190
    assert not {p.id[:-5] for p in egitim} & {p.id[:-5] for p in dogrulama}
    assert split_validation(parcalar) == (egitim, dogrulama)


def test_tek_kayitta_son_parcalar_ayrilir():
    parcalar = [_parca(f"k_{n:04d}") for n in range(1, 41)]
    egitim, dogrulama = split_validation(parcalar)
    assert [p.id for p in dogrulama] == ["k_0039", "k_0040"]
    assert len(egitim) == 38
    assert split_validation(parcalar[:1]) == (parcalar[:1], [])


def test_dolu_klasore_yazilmaz(klasor, tmp_path):
    hedef = tmp_path / "cikti"
    hedef.mkdir()
    (hedef / "not.txt").write_text("kalsın", encoding="utf-8")
    with pytest.raises(ValueError, match="üzerine yazılmaz"):
        export_dataset(klasor, hedef, "kokoro")
    assert [p.name for p in hedef.iterdir()] == ["not.txt"]
    with pytest.raises(ValueError, match="parçaların klasöründe olamaz"):
        export_dataset(klasor, klasor / "cikti", "kokoro")


def test_yarim_veri_seti_kalmaz(klasor, tmp_path, monkeypatch):
    import prengine.export as aktarma

    def bozul(*_):
        raise OSError(28, "dolu")

    monkeypatch.setattr(aktarma, "_write_profile", bozul)
    with pytest.raises(OSError):
        export_dataset(klasor, tmp_path / "cikti", "kokoro")
    assert not (tmp_path / "cikti").exists()


def test_hatalar_nedenini_soyler(klasor, tmp_path):
    with pytest.raises(ValueError, match="bilinmeyen biçim.*piper"):
        export_dataset(klasor, tmp_path / "c", "kokoro", format="yok")
    for yazi in klasor.glob("*.txt"):
        yazi.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="2 parçanın hepsi elendi"):
        export_dataset(klasor, tmp_path / "c", "kokoro")
    assert not (tmp_path / "c").exists()


def _calistir(*arg):
    return subprocess.run(
        [sys.executable, "-m", "prengine.cli", "export", *map(str, arg)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_komut(klasor, tmp_path):
    _ses(klasor / "c_0001.wav", "")
    sonuc = _calistir(klasor, tmp_path / "cikti", "--profile", "kokoro")
    assert sonuc.returncode == 0, sonuc.stderr
    satirlar = sonuc.stdout.splitlines()
    assert satirlar[0].startswith("alınmadı c_0001: ")
    assert satirlar[-1].startswith("cikti (styletts2): 1 eğitim, 1 doğrulama parçası, ")
    tekrar = _calistir(klasor, tmp_path / "cikti", "--profile", "kokoro")
    assert tekrar.returncode == 2
    assert "üzerine yazılmaz" in tekrar.stderr and "Traceback" not in tekrar.stderr
    yok = _calistir(tmp_path / "yok", tmp_path / "c2", "--profile", "kokoro")
    assert yok.returncode == 2 and "yok" in yok.stderr
