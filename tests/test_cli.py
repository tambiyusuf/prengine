"""Görev 09: komut satırı."""

from __future__ import annotations

import io
import subprocess
import sys
import wave
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import numpy as np


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "prengine.cli", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _run_ses(*args: str) -> tuple[int, str, str]:
    from prengine.cli import main

    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        kod = main(list(args))
    return kod, out.getvalue(), err.getvalue()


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


def test_cli_split_basarili(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "prengine.audio.segment.detect_speech",
        lambda _ses: [(1, 5), (8, 12)],
    )
    girdi = _cli_wav(tmp_path / "uzun.wav", 24000, saniye=14)
    klasor = tmp_path / "parcalar"
    kod, cikti, _ = _run_ses(
        "split",
        str(girdi),
        str(klasor),
        "--min-sec",
        "2",
        "--max-sec",
        "12",
    )
    assert kod == 0
    assert "uzun.wav:" in cikti and "parça" in cikti
    assert len(list(klasor.glob("uzun_*.wav"))) == 2


def test_cli_split_elendi_satiri(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "prengine.audio.segment.detect_speech",
        lambda _ses: [(1, 5), (9, 9.5)],
    )
    girdi = _cli_wav(tmp_path / "kayit.wav", 24000, saniye=12)
    kod, cikti, _ = _run_ses("split", str(girdi), str(tmp_path / "out"))
    assert kod == 0
    assert "elendi" in cikti
    assert "en az 2 sn" in cikti


def test_cli_split_mevcut_dosya(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "prengine.audio.segment.detect_speech",
        lambda _ses: [(1, 5)],
    )
    girdi = _cli_wav(tmp_path / "uzun.wav", 24000, saniye=8)
    klasor = tmp_path / "parcalar"
    klasor.mkdir()
    (klasor / "uzun_0001.wav").write_bytes(b"eski")
    kod, _, hata = _run_ses("split", str(girdi), str(klasor))
    assert kod == 2
    assert "uzun_0001.wav" in hata
    assert "zaten var" in hata
    assert (klasor / "uzun_0001.wav").read_bytes() == b"eski"


def test_cli_split_konusma_yok(tmp_path, monkeypatch):
    monkeypatch.setattr("prengine.audio.segment.detect_speech", lambda _ses: [])
    girdi = _cli_wav(tmp_path / "sessiz.wav", 24000, saniye=3)
    kod, _, hata = _run_ses("split", str(girdi), str(tmp_path / "out"))
    assert kod == 2
    assert "sessiz.wav" in hata
    assert "konuşma bulunamadı" in hata
    assert hata.count("konuşma bulunamadı") == 1


def test_cli_split_ozet_kaydedilen_sure(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "prengine.audio.segment.detect_speech",
        lambda _ses: [(1, 5), (8, 12)],
    )
    girdi = _cli_wav(tmp_path / "uzun.wav", 24000, saniye=14)
    kod, cikti, _ = _run_ses("split", str(girdi), str(tmp_path / "parcalar"))
    assert kod == 0
    assert "2 parça, 9 sn" in cikti
    assert "14 sn" not in cikti


def test_cli_split_klasor_dosyasi(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "prengine.audio.segment.detect_speech",
        lambda _ses: [(1, 5)],
    )
    girdi = _cli_wav(tmp_path / "uzun.wav", 24000, saniye=8)
    dosya = tmp_path / "cikti.wav"
    dosya.write_bytes(b"degil klasor")
    kod, _, hata = _run_ses("split", str(girdi), str(dosya))
    assert kod == 2
    assert "cikti.wav" in hata
    assert "dosya" in hata and "klasör" in hata


def test_cli_split_klasor_izni(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "prengine.audio.segment.detect_speech",
        lambda _ses: [(1, 5)],
    )
    girdi = _cli_wav(tmp_path / "uzun.wav", 24000, saniye=8)
    klasor = tmp_path / "parcalar"
    klasor.mkdir()
    gercek = Path.exists

    def exists(self):
        if self == klasor or (self.parent == klasor and self.suffix == ".wav"):
            raise PermissionError(13, "Permission denied", "deneme")
        return gercek(self)

    monkeypatch.setattr(Path, "exists", exists)
    kod, _, hata = _run_ses("split", str(girdi), str(klasor))
    assert kod == 2
    assert "parcalar" in hata
    assert "erişilemiyor" in hata
    assert "Permission denied" not in hata


def test_cli_split_ust_yol_dosya(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "prengine.audio.segment.detect_speech",
        lambda _ses: [(1, 5)],
    )
    girdi = _cli_wav(tmp_path / "uzun.wav", 24000, saniye=8)
    (tmp_path / "dosya").write_bytes(b"bu bir dosya")
    kod, _, hata = _run_ses("split", str(girdi), str(tmp_path / "dosya" / "alt"))
    assert kod == 2
    assert "dosya" in hata
    assert "dosya, klasör değil" in hata


def test_cli_manifest_txt_okuma_izni(tmp_path, monkeypatch):
    klasor = tmp_path / "parcalar"
    _cli_manifest_wav(klasor / "kayit.wav", yazi="Metin.")
    gercek = Path.read_text

    def read_text(self, *args, **kwargs):
        if self.name == "kayit.txt":
            raise PermissionError(13, "denied", "kayit.txt")
        return gercek(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_text)
    kod, _, hata = _run_ses("manifest", str(klasor))
    assert kod == 2
    assert "kayit.txt" in hata
    assert "okuma izni" in hata
    assert "defter yazılamadı" not in hata


def test_cli_manifest_ozet_nokta(tmp_path, monkeypatch):
    klasor = tmp_path / "veri"
    klasor.mkdir()
    _cli_manifest_wav(klasor / "a.wav", yazi="Metin.")
    monkeypatch.chdir(klasor)
    kod, cikti, _ = _run_ses("manifest", ".")
    assert kod == 0
    assert "veri: 1 ses, 1 sn; 1 yazılı, 0 yazısız\n" in cikti


def test_cli_transcribe_atlanan_okunamaz(tmp_path, monkeypatch):
    _sahte_yaziya_dok(monkeypatch)
    klasor = tmp_path / "parcalar"
    klasor.mkdir()
    _cli_wav(klasor / "iyi.wav", 16000)
    (klasor / "bozuk.wav").write_bytes(b"degil wav")
    kod, cikti, hata = _run_ses(
        "transcribe",
        str(klasor),
        "--model",
        str(tmp_path / "model"),
    )
    assert kod == 2
    assert (klasor / "iyi.txt").read_text(encoding="utf-8") == "Merhaba dünya."
    assert "bozuk.wav" in hata
    assert "; 1 atlandı\n" in cikti
    assert "WAV olarak okunamadı" in hata


def test_cli_transcribe_uzun_ses_atlandi(tmp_path, monkeypatch):
    _sahte_yaziya_dok(monkeypatch)
    klasor = tmp_path / "parcalar"
    klasor.mkdir()
    _cli_wav(klasor / "iyi.wav", 16000)
    _cli_wav(klasor / "uzun.wav", 16000, saniye=31)

    def yukle(_yol, threads=4):
        def dok(ses):
            if ses.duration > 30:
                raise ValueError(
                    f"{ses.source}: 31 sn sürüyor, model tek seferde en çok 30 sn "
                    "alıyor, gerisi yazılmazdı. Önce `prengine split` ile bölün."
                )
            return "Kısa."

        return dok

    monkeypatch.setattr("prengine.audio.load_transcriber", yukle)
    kod, cikti, hata = _run_ses(
        "transcribe",
        str(klasor),
        "--model",
        str(tmp_path / "model"),
    )
    assert kod == 0
    assert "uzun.wav" in hata
    assert "; 1 atlandı\n" in cikti
    assert (klasor / "iyi.txt").is_file()


def test_cli_transcribe_ozet_nokta(tmp_path, monkeypatch):
    _sahte_yaziya_dok(monkeypatch)
    klasor = tmp_path / "parcalar"
    klasor.mkdir()
    _cli_wav(klasor / "a.wav", 16000)
    monkeypatch.chdir(klasor)
    kod, cikti, _ = _run_ses(
        "transcribe",
        ".",
        "--model",
        str(tmp_path / "model"),
    )
    assert kod == 0
    assert "parcalar: 1 ses; 1 yazıya döküldü, 0 zaten yazılıydı\n" in cikti


def test_cli_split_hatali_sure(tmp_path):
    girdi = _cli_wav(tmp_path / "a.wav", 24000)
    kod, _, hata = _run_ses(
        "split",
        str(girdi),
        str(tmp_path / "out"),
        "--max-sec",
        "1",
    )
    assert kod == 2
    assert "max_sec" in hata


def _cli_manifest_wav(yol, saniye=1.0, yazi=None):
    import wave as wave_mod

    yol.parent.mkdir(parents=True, exist_ok=True)
    with wave_mod.open(str(yol), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(8000)
        f.writeframes(b"\0\0" * round(saniye * 8000))
    if yazi is not None:
        yol.with_suffix(".txt").write_text(yazi, encoding="utf-8")


def test_cli_manifest_yazili_ve_yazisiz(tmp_path):
    klasor = tmp_path / "parcalar"
    _cli_manifest_wav(klasor / "kayit_0001.wav", yazi="Merhaba.")
    _cli_manifest_wav(klasor / "kayit_0002.wav")
    _cli_manifest_wav(klasor / "kayit_0003.wav")
    sonuc = _run("manifest", str(klasor))
    assert sonuc.returncode == 0
    assert "yazısı yok: kayit_0002.wav\n" in sonuc.stdout
    assert "yazısı yok: kayit_0003.wav\n" in sonuc.stdout
    assert "parcalar: 3 ses, 3 sn; 1 yazılı, 2 yazısız\n" in sonuc.stdout
    assert (klasor / "manifest.jsonl").is_file()


def test_cli_manifest_elle_duzeltme_sonrasi(tmp_path):
    klasor = tmp_path / "parcalar"
    _cli_manifest_wav(klasor / "a.wav")
    sonuc = _run("manifest", str(klasor))
    assert sonuc.returncode == 0
    assert "yazısı yok: a.wav" in sonuc.stdout
    (klasor / "a.txt").write_text("Yeni metin.", encoding="utf-8")
    sonuc2 = _run("manifest", str(klasor))
    assert sonuc2.returncode == 0
    assert "yazısı yok" not in sonuc2.stdout
    assert "1 yazılı, 0 yazısız" in sonuc2.stdout
    satir = (klasor / "manifest.jsonl").read_text(encoding="utf-8").strip()
    assert "Yeni metin." in satir


def test_cli_manifest_bos_klasor(tmp_path):
    klasor = tmp_path / "bos"
    klasor.mkdir()
    sonuc = _run("manifest", str(klasor))
    assert sonuc.returncode == 2
    assert "bos" in sonuc.stderr
    assert "WAV dosyası yok" in sonuc.stderr


def _sahte_yaziya_dok(monkeypatch, metin: str = "Merhaba dünya."):
    def yukle(_yol, threads=4):
        return lambda _ses: metin

    monkeypatch.setattr("prengine.audio.load_transcriber", yukle)


def test_cli_transcribe_ozet(tmp_path, monkeypatch):
    _sahte_yaziya_dok(monkeypatch)
    klasor = tmp_path / "parcalar"
    klasor.mkdir()
    _cli_wav(klasor / "a.wav", 16000)
    _cli_wav(klasor / "b.wav", 16000)
    (klasor / "b.txt").write_text("Elle yazılmış.", encoding="utf-8")
    kod, cikti, _ = _run_ses(
        "transcribe",
        str(klasor),
        "--model",
        str(tmp_path / "model"),
        "--threads",
        "2",
    )
    assert kod == 0
    assert cikti.startswith(
        "yazıya dökülüyor; süre modelin boyuna göre değişir"
    )
    assert "parcalar: 2 ses; 1 yazıya döküldü, 1 zaten yazılıydı\n" in cikti
    assert (klasor / "a.txt").read_text(encoding="utf-8") == "Merhaba dünya."
    assert (klasor / "manifest.jsonl").is_file()


def test_cli_transcribe_bos_yazi(tmp_path, monkeypatch):
    _sahte_yaziya_dok(monkeypatch, metin="   ")
    klasor = tmp_path / "sesler"
    klasor.mkdir()
    _cli_wav(klasor / "sessiz.wav", 16000)
    kod, cikti, _ = _run_ses(
        "transcribe",
        str(klasor),
        "--model",
        str(tmp_path / "model"),
    )
    assert kod == 0
    assert "yazı çıkmadı: sessiz.wav\n" in cikti
    assert not (klasor / "sessiz.txt").exists()


def test_cli_transcribe_model_yuklenmez(tmp_path):
    klasor = tmp_path / "parcalar"
    klasor.mkdir()
    _cli_wav(klasor / "a.wav", 16000)
    kod, cikti, hata = _run_ses(
        "transcribe",
        str(klasor),
        "--model",
        str(tmp_path / "yok"),
    )
    assert kod == 2
    assert "yok: model bulunamadı" in hata
    assert "yazıya dökülüyor" in cikti
    assert not (klasor / "a.txt").exists()


def test_cli_split_model_yazar(tmp_path, monkeypatch):
    from prengine.audio import Audio, Segment

    _sahte_yaziya_dok(monkeypatch)

    def bol(ses, _dok, **_ayar):
        ornek = Audio(ses.samples[:100], ses.sample_rate, ses.source)
        return [
            Segment(ornek, 0.0, 1.0, text="Bir cümle.", sentence=True),
            Segment(ornek, 1.0, 2.0, text="Devam.", sentence=False),
        ]

    monkeypatch.setattr("prengine.audio.segment_by_sentence", bol)
    monkeypatch.setattr(
        "prengine.audio.segment.detect_speech",
        lambda _ses: [(0, 2)],
    )
    girdi = _cli_wav(tmp_path / "uzun.wav", 24000, saniye=4)
    klasor = tmp_path / "cikti"
    kod, cikti, _ = _run_ses(
        "split",
        str(girdi),
        str(klasor),
        "--model",
        str(tmp_path / "model"),
        "--min-sec",
        "1",
        "--max-sec",
        "12",
    )
    assert kod == 0
    assert "; 1 parça cümle sonunda bitiyor\n" in cikti
    assert (klasor / "uzun_0001.txt").read_text(encoding="utf-8") == "Bir cümle."
    assert (klasor / "manifest.jsonl").is_file()


def test_cli_split_model_mevcut_txt(tmp_path, monkeypatch):
    _sahte_yaziya_dok(monkeypatch)
    monkeypatch.setattr(
        "prengine.audio.segment.detect_speech",
        lambda _ses: [(1, 5)],
    )
    girdi = _cli_wav(tmp_path / "uzun.wav", 24000, saniye=8)
    klasor = tmp_path / "parcalar"
    klasor.mkdir()
    (klasor / "uzun_0001.txt").write_text("eski", encoding="utf-8")
    kod, _, hata = _run_ses(
        "split",
        str(girdi),
        str(klasor),
        "--model",
        str(tmp_path / "model"),
    )
    assert kod == 2
    assert "uzun_0001.txt" in hata
    assert "zaten var" in hata
    assert list(klasor.glob("uzun_*.wav")) == []