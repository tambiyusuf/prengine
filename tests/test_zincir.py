"""Ham kayıttan eğitim klasörüne tek komut. Model yerine sahte bir yazıcı kullanılır."""

from __future__ import annotations

import subprocess
import sys

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("av")

from prengine.audio import Audio, save_wav  # noqa: E402
from prengine.manifest import read_manifest  # noqa: E402
from prengine.pipeline import build_dataset, find_recordings  # noqa: E402

HIZ = 24000
CUMLE = "Bugün hava çok güzel, sahile indik."


def _kayit(yol, cumle_sayisi=3, yazi=None):
    """Üçer saniyelik sesler, aralarında bir saniye sessizlik."""
    yol.parent.mkdir(parents=True, exist_ok=True)
    t = np.arange(3 * HIZ) / HIZ
    ses = 0.2 * np.sin(2 * np.pi * 220 * t) * (1 + 0.5 * np.sin(2 * np.pi * 4 * t))
    bos = np.zeros(HIZ)
    dizi = np.concatenate([bos, *([ses, bos] * cumle_sayisi)]).astype(np.float32)
    save_wav(Audio(dizi, HIZ), yol)
    if yazi:
        yol.with_suffix(".txt").write_text(yazi, encoding="utf-8")


def _yazici(ses):
    return " ".join([CUMLE] * max(1, round(ses.duration / 4)))


@pytest.fixture
def ham(tmp_path):
    kok = tmp_path / "ham"
    _kayit(kok / "ali" / "ders.wav")
    _kayit(kok / "veli" / "kisa.wav", 1, "Yarın sabah erkenden yola çıkarız.")
    return kok


def test_bastan_sona(ham, tmp_path):
    satirlar = []
    sonuc = build_dataset(
        ham, tmp_path / "c", "kokoro", transcribe=_yazici, max_sec=6, progress=satirlar.append
    )
    assert [(k.name, k.error) for k in sonuc.recordings] == [
        ("ali/ders.wav", ""),
        ("veli/kisa.wav", ""),
    ]
    assert sonuc.recordings[0].parts == 3
    assert sonuc.export is not None and sonuc.export.folder == tmp_path / "c" / "kokoro"
    assert len(sonuc.export.train) + len(sonuc.export.validation) == 4
    assert sonuc.export.speakers == {"ali": 0, "veli": 1}
    kaynak = {k.id: k.text_source for k in read_manifest(tmp_path / "c" / "parcalar")}
    assert kaynak["veli/kisa_0001"] == "user" and kaynak["ali/ders_0001"] == "model"
    rapor = (tmp_path / "c" / "rapor.md").read_text(encoding="utf-8")
    assert "| ali | 3 |" in rapor and str(tmp_path) not in rapor
    assert any("[1/2] ali/ders.wav: 3 parça" in s for s in satirlar)
    assert not (tmp_path / "c" / ".yarim").exists()


def test_yeniden_calisinca_duzeltme_kullanilir(ham, tmp_path):
    cikti = tmp_path / "c"
    build_dataset(ham, cikti, "kokoro", transcribe=_yazici, max_sec=6)
    yazi = cikti / "parcalar" / "ali" / "ders_0001.txt"
    yazi.write_text("Akşam hep birlikte sinemaya gidiyoruz.", encoding="utf-8")
    _kayit(ham / "ali" / "yeni.wav", 2)

    def yalniz_yeni(ses):
        assert ses.source == "yeni.wav"
        return _yazici(ses)

    sonuc = build_dataset(ham, cikti, "kokoro", transcribe=yalniz_yeni)
    metinler = {p.id: p.text for p in (*sonuc.export.train, *sonuc.export.validation)}
    assert metinler["ali/ders_0001"] == "Akşam hep birlikte sinemaya gidiyoruz."
    assert "ali/yeni_0002" in metinler
    assert not (cikti / ".kokoro.eski").exists()
    # ikinci profil aynı parçaları kullanır
    assert build_dataset(ham, cikti, "f5tts").export.format == "f5tts"
    assert (cikti / "kokoro").is_dir()


def test_yazisiz_parca_sonradan_dokulur(tmp_path):
    _kayit(tmp_path / "uzun.wav")
    sonuc = build_dataset(tmp_path / "uzun.wav", tmp_path / "c", "kokoro", max_sec=6)
    assert (sonuc.untranscribed, sonuc.export) == (3, None)
    assert "veri seti yazılmadı" in (tmp_path / "c" / "rapor.md").read_text(encoding="utf-8")
    sonuc = build_dataset(tmp_path / "uzun.wav", tmp_path / "c", "kokoro", transcribe=_yazici)
    assert sonuc.untranscribed == 0 and sonuc.export is not None
    assert {k.text_source for k in read_manifest(tmp_path / "c" / "parcalar")} == {"model"}


def test_bozuk_kayit_digerlerini_durdurmaz(ham, tmp_path):
    (ham / "ali" / "bozuk.mp3").write_bytes(b"abc" * 500)
    _kayit(ham / "ali" / "uzun_yazili.wav", 4, CUMLE)
    sonuc = build_dataset(ham, tmp_path / "c", "kokoro", transcribe=_yazici)
    hatalar = {k.name: k.error for k in sonuc.recordings if k.error}
    assert set(hatalar) == {"ali/bozuk.mp3", "ali/uzun_yazili.wav"}
    assert "hangi parçaya düşer bilinemez" in hatalar["ali/uzun_yazili.wav"]
    assert sonuc.export is not None
    assert "bozuk.mp3" in (tmp_path / "c" / "rapor.md").read_text(encoding="utf-8")


def test_supheli_parca_karari(ham, tmp_path):
    (ham / "veli" / "kisa.txt").write_text("Olur mu? " * 4, encoding="utf-8")
    sonuc = build_dataset(ham, tmp_path / "c", "kokoro", transcribe=_yazici)
    assert sonuc.suspicious == 1
    assert "## Alınmayan parçalar (1)" in (tmp_path / "c" / "rapor.md").read_text("utf-8")
    yol = tmp_path / "c" / "parcalar" / "kontrol.tsv"
    metin = yol.read_text(encoding="utf-8").replace("kisa_0001\t", "kisa_0001\ttut", 1)
    yol.write_text(metin, encoding="utf-8")
    assert build_dataset(ham, tmp_path / "c", "kokoro").suspicious == 0


def test_baskasinin_dosyasi_silinmez(ham, tmp_path):
    cikti = tmp_path / "c"
    build_dataset(ham, cikti, "kokoro", transcribe=_yazici)
    (cikti / "kokoro" / "epoch_1.bin").write_text("model", encoding="utf-8")
    with pytest.raises(ValueError, match="epoch_1.bin.*yenilenmedi"):
        build_dataset(ham, cikti, "kokoro")
    assert (cikti / "kokoro" / "epoch_1.bin").exists()
    dolu = tmp_path / "dolu"
    dolu.mkdir()
    (dolu / "not.txt").write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="bu komutla oluşturulmamış"):
        build_dataset(ham, dolu, "kokoro")


def test_hata_olursa_eski_veri_seti_kalir(ham, tmp_path, monkeypatch):
    import prengine.export as aktarma

    cikti = tmp_path / "c"
    build_dataset(ham, cikti, "kokoro", transcribe=_yazici)
    onceki = (cikti / "kokoro" / "train_list.txt").read_bytes()

    def bozul(*_):
        raise OSError(28, "dolu")

    monkeypatch.setattr(aktarma, "_write_profile", bozul)
    with pytest.raises(OSError):
        build_dataset(ham, cikti, "kokoro")
    assert (cikti / "kokoro" / "train_list.txt").read_bytes() == onceki


def test_ayarlar(ham, tmp_path):
    with pytest.raises(ValueError, match="çıktı klasörü kayıtların klasöründe"):
        build_dataset(ham, ham / "c", "kokoro")
    build_dataset(ham, tmp_path / "c", "xtts", transcribe=_yazici)
    with pytest.raises(ValueError, match="max_sec 12 verildi.*11 ile"):
        build_dataset(ham, tmp_path / "c", "xtts", max_sec=12)


def test_kayit_bulma(tmp_path):
    with pytest.raises(FileNotFoundError, match="yok: kayıt ya da klasör bulunamadı"):
        find_recordings(tmp_path / "yok")
    with pytest.raises(ValueError, match="ses ya da video kaydı yok"):
        find_recordings(tmp_path)
    (tmp_path / "a.mp3").touch()
    (tmp_path / "a.wav").touch()
    with pytest.raises(ValueError, match="aynı adı taşıyorlar"):
        find_recordings(tmp_path)


def _calistir(*arg):
    return subprocess.run(
        [sys.executable, "-m", "prengine.cli", "build", *map(str, arg)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_komut(ham, tmp_path):
    sonuc = _calistir(ham, tmp_path / "c", "--profile", "kokoro", "--max-sec", 6)
    assert sonuc.returncode == 0, sonuc.stderr
    assert "3 parçanın yazısı yok" in sonuc.stdout
    assert sonuc.stdout.splitlines()[-1].startswith("c/kokoro (styletts2): 1 eğitim, 0 doğrulama")
    yok = _calistir(tmp_path / "yok", tmp_path / "d", "--profile", "kokoro")
    assert yok.returncode == 2 and "bulunamadı" in yok.stderr
    assert "Traceback" not in yok.stderr and not (tmp_path / "d").exists()
