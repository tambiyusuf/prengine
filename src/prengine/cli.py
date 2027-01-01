"""prengine komut satırı."""

from __future__ import annotations

import argparse
import errno
import logging
import sys
import warnings
from collections.abc import Mapping
from pathlib import Path

from prengine import __version__, chunk_text, normalize_text, prepare, to_ipa


def _stderr_hata(mesaj: str) -> None:
    sys.stderr.write(mesaj.rstrip("\n") + "\n")


def _uyari_tek_satir(
    message: Warning | str,
    category: type[Warning],
    filename: str,
    lineno: int,
    file: object | None = None,
    line: str | None = None,
) -> None:
    del category, filename, lineno, line
    hedef = file if file is not None else sys.stderr
    hedef.write(str(message).rstrip("\n") + "\n")  # type: ignore[union-attr]


def _excepthook(exc_type, exc, _tb) -> None:  # noqa: ANN001
    if exc_type is KeyboardInterrupt:
        sys.exit(130)
    if isinstance(exc, (ValueError, TypeError, FileNotFoundError)):
        _stderr_hata(str(exc))
        sys.exit(2)
    if exc is not None:
        _stderr_hata(str(exc))
        sys.exit(2)


def _sure_metni(saniye: float) -> str:
    return f"{saniye:.1f}".replace(".", ",")


def _disk_dolu(hata: OSError) -> bool:
    return hata.errno == errno.ENOSPC


def _izin_hatasi(hata: OSError) -> bool:
    return isinstance(hata, PermissionError) or hata.errno in (errno.EACCES, errno.EPERM)


def _erisim_izni_yok(hedef: Path) -> str:
    return (
        f"{hedef.name}: çıktı klasörüne erişilemiyor, okuma izni yok. "
        "Klasör izinlerini kontrol edin ya da yazılabilir bir çıktı klasörü verin."
    )


def _ust_yol_dosya_mi(hedef: Path) -> str | None:
    for aday in (hedef, *hedef.parents):
        try:
            var = aday.exists()
        except OSError as hata:
            if _izin_hatasi(hata):
                return _erisim_izni_yok(hedef)
            raise
        if var and not aday.is_dir():
            return (
                f"{aday.name}: bu yol bir dosya, klasör değil. "
                "Çıktı için dosya değil, üzerine klasör açılabilecek bir yol verin."
            )
        if aday == aday.parent:
            break
    return None


def _ozet_klasor_adi(klasor: Path) -> str:
    return klasor.resolve().name


def _cikti_klasoru_hatasi(klasor: Path) -> str | None:
    dosya = _ust_yol_dosya_mi(klasor)
    if dosya is not None:
        return dosya
    if not klasor.exists():
        return None
    try:
        klasor.iterdir()
    except OSError as hata:
        if _izin_hatasi(hata):
            return _erisim_izni_yok(klasor)
    return None


def _dosya_var_mi(yol: Path) -> tuple[bool, str | None]:
    try:
        return yol.exists(), None
    except OSError as hata:
        if _izin_hatasi(hata):
            return False, _erisim_izni_yok(yol.parent)
        raise


def _klasor_olustur(klasor: Path) -> str | None:
    ad = klasor.name
    dosya = _ust_yol_dosya_mi(klasor)
    if dosya is not None:
        return dosya
    if klasor.exists() and not klasor.is_dir():
        return (
            f"{ad}: bu yol bir dosya, klasör değil. "
            "Parça dosyaları için boş bir klasör adı verin."
        )
    try:
        klasor.mkdir(parents=True, exist_ok=True)
    except OSError as hata:
        if _izin_hatasi(hata):
            return (
                f"{ad}: çıktı klasörü oluşturulamadı, yazma izni yok. "
                "Üst klasör izinlerini kontrol edin ya da yazılabilir bir yere taşıyın."
            )
        if _disk_dolu(hata) or hata.errno == errno.ENOTDIR:
            if hata.errno == errno.ENOTDIR:
                return _ust_yol_dosya_mi(klasor) or (
                    f"{ad}: çıktı klasörü oluşturulamadı, üst yol klasör değil. "
                    "Dosya adının altına klasör açılamaz; başka bir çıktı yolu verin."
                )
            return (
                f"{ad}: disk dolu, çıktı klasörü oluşturulamadı. "
                "Boş alan açıp yeniden deneyin."
            )
        return (
            f"{ad}: çıktı klasörü oluşturulamadı. "
            "Yolu ve üst klasör izinlerini kontrol edin."
        )
    return None


def _manifest_yazma_hatasi(hata: OSError, klasor: Path) -> str:
    ad = "manifest.jsonl"
    if isinstance(hata, PermissionError) or hata.errno in (errno.EACCES, errno.EPERM):
        return (
            f"{ad}: kayıt defteri yazılamadı, klasöre yazma izni yok ({klasor.name}). "
            "Klasör izinlerini kontrol edin ya da yazılabilir bir yere taşıyın."
        )
    if _disk_dolu(hata):
        return (
            f"{ad}: disk dolu, kayıt defteri yazılamadı. Boş alan açıp yeniden deneyin."
        )
    return (
        f"{ad}: kayıt defteri yazılamadı. "
        "Klasör izinlerini ve disk alanını kontrol edin."
    )


def _manifest_izin_hatasi(hata: PermissionError, klasor: Path) -> str:
    dosya = getattr(hata, "filename", None)
    if dosya is not None:
        yol = Path(dosya)
        ad = yol.name
        if ad in ("manifest.jsonl", "manifest.jsonl.yarim"):
            return _manifest_yazma_hatasi(hata, klasor)
        if ad.lower().endswith((".wav", ".txt")):
            return (
                f"{ad}: dosya okunamadı, okuma izni yok. "
                "Dosya izinlerini kontrol edin ya da dosyayı başka klasöre taşıyın."
            )
    return _manifest_yazma_hatasi(hata, klasor)


def _defter_kur(klasor: Path, **kwargs) -> tuple[object | None, int]:
    from prengine.manifest import build_manifest

    try:
        return build_manifest(klasor, **kwargs), 0
    except PermissionError as hata:
        _stderr_hata(_manifest_izin_hatasi(hata, klasor))
        return None, 2
    except (ValueError, TypeError, FileNotFoundError) as hata:
        _stderr_hata(str(hata))
        return None, 2
    except OSError as hata:
        if _disk_dolu(hata):
            _stderr_hata(_manifest_yazma_hatasi(hata, klasor))
            return None, 2
        if _izin_hatasi(hata):
            if isinstance(hata, PermissionError):
                _stderr_hata(_manifest_izin_hatasi(hata, klasor))
            else:
                _stderr_hata(_manifest_yazma_hatasi(hata, klasor))
            return None, 2
        _stderr_hata(_manifest_yazma_hatasi(hata, klasor))
        return None, 2


def _model_suresi_asimi(mesaj: str) -> bool:
    return "model tek seferde" in mesaj and "sn alıyor" in mesaj


def _ses_dosyasi_hatasi(ad: str, hata: BaseException) -> str:
    if isinstance(hata, FileNotFoundError):
        return (
            f"{ad}: dosya bulunamadı. Yolu kontrol edin ya da kaydı yeniden klasöre koyun."
        )
    if isinstance(hata, PermissionError) or (
        isinstance(hata, OSError) and _izin_hatasi(hata)
    ):
        return (
            f"{ad}: ses dosyası okunamadı, okuma izni yok. "
            "Dosya izinlerini kontrol edin."
        )
    if isinstance(hata, (ValueError, TypeError)):
        return str(hata)
    if isinstance(hata, OSError) and _disk_dolu(hata):
        return f"{ad}: disk dolu, ses okunamadı. Boş alan açıp yeniden deneyin."
    return (
        f"{ad}: ses dosyası okunamadı. Kaydı `prengine standardize` ile deneyin "
        "ya da bozuk dosyayı klasörden çıkarın."
    )


_STT_BILGI = (
    "yazıya dökülüyor; süre modelin boyuna göre değişir, "
    "büyük modeller ekran kartsız bilgisayarda kayıttan uzun sürebilir"
)


def _wav_yazma_hatasi(hata: OSError, dosya: Path) -> str:
    ad = dosya.name
    if isinstance(hata, PermissionError) or hata.errno in (errno.EACCES, errno.EPERM):
        return (
            f"{ad}: çıktı dosyasına yazma izni yok. Klasör ve dosya izinlerini kontrol edin."
        )
    if hata.errno == errno.ENOENT:
        return (
            f"{ad}: çıktı klasörü bulunamadı ({dosya.parent.name}). "
            "Önce klasörü oluşturun ya da geçerli bir çıktı yolu verin."
        )
    if _disk_dolu(hata):
        return f"{ad}: disk dolu, WAV yazılamadı. Boş alan açıp yeniden deneyin."
    return (
        f"{ad}: çıktı dosyası yazılamadı. Yolu, izinleri ve disk alanını kontrol edin."
    )


def _txt_yazma_hatasi(hata: OSError, dosya: Path) -> str:
    ad = dosya.name
    if isinstance(hata, PermissionError) or hata.errno in (errno.EACCES, errno.EPERM):
        return (
            f"{ad}: yazı dosyasına yazma izni yok. Klasör ve dosya izinlerini kontrol edin."
        )
    if hata.errno == errno.ENOENT:
        return (
            f"{ad}: çıktı klasörü bulunamadı ({dosya.parent.name}). "
            "Önce klasörü oluşturun ya da geçerli bir çıktı yolu verin."
        )
    if _disk_dolu(hata):
        return f"{ad}: disk dolu, yazı dosyası yazılamadı. Boş alan açıp yeniden deneyin."
    return (
        f"{ad}: yazı dosyası yazılamadı. Yolu, izinleri ve disk alanını kontrol edin."
    )


def _zaman_damgasi(saniye: float) -> str:
    dakika = int(saniye // 60)
    kalan = saniye - dakika * 60
    metin = f"{kalan:.1f}".replace(".", ",")
    return f"{dakika}:{metin}" if dakika else metin


def _sure_uzun(saniye: float) -> str:
    toplam = int(round(saniye))
    dakika, sn = divmod(toplam, 60)
    if dakika:
        return f"{dakika} dk {sn} sn"
    return f"{sn} sn"


def _ses_uyarilari_ac() -> logging.Handler:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(message)s"))
    kayit = logging.getLogger("prengine.audio")
    kayit.addHandler(handler)
    kayit.setLevel(logging.WARNING)
    return handler


def _ses_uyarilari_kapat(handler: logging.Handler) -> None:
    kayit = logging.getLogger("prengine.audio")
    kayit.removeHandler(handler)


def _ses_calistir(islem) -> int:
    try:
        import prengine.audio as ses  # noqa: F401
    except ImportError as hata:
        _stderr_hata(str(hata))
        return 2
    uyari = _ses_uyarilari_ac()
    try:
        return islem()
    finally:
        _ses_uyarilari_kapat(uyari)


def _veri_seti_hatasi(hata: OSError, cikti: str) -> str:
    ad = Path(hata.filename).name if hata.filename else Path(cikti).name
    if _disk_dolu(hata):
        neden = "disk dolu. Boş alan açıp yeniden deneyin"
    elif _izin_hatasi(hata):
        neden = "izin yok. Klasör izinlerini kontrol edin ya da başka bir yer verin"
    else:
        neden = "dosya okunamadı ya da yazılamadı. Diski ve klasör yolunu kontrol edin"
    return f"{ad}: veri seti yazılamadı, {neden}."


def _wav_kaydet(save_wav, ses, yol: Path) -> int:
    try:
        save_wav(ses, yol)
        return 0
    except OSError as hata:
        _stderr_hata(_wav_yazma_hatasi(hata, yol))
        return 2


def _txt_kaydet(metin: str, yol: Path) -> int:
    try:
        yol.write_text(metin, encoding="utf-8")
        return 0
    except OSError as hata:
        _stderr_hata(_txt_yazma_hatasi(hata, yol))
        return 2


def _model_hatasi(hata: Exception) -> int:
    _stderr_hata(str(hata))
    return 2


def _sozluk_yukle(yol: str) -> dict[str, str]:
    from prengine.text.errors import dict_file_missing, dict_file_no_tab

    out: dict[str, str] = {}
    try:
        kaynak = Path(yol).open(encoding="utf-8", newline="")
    except FileNotFoundError as hata:
        raise dict_file_missing(yol) from hata
    with kaynak as f:
        for satir_no, satir in enumerate(f, 1):
            satir = satir.rstrip("\n\r")
            if not satir.strip():
                continue
            if "\t" not in satir:
                raise dict_file_no_tab(yol, satir_no)
            yazim, okunus = satir.split("\t", 1)
            out[yazim] = okunus
    return out


def _satirlari_isle(fn) -> int:
    try:
        for satir in sys.stdin:
            satir = satir.rstrip("\n\r")
            sys.stdout.write(fn(satir) + "\n")
    except (ValueError, TypeError) as hata:
        _stderr_hata(str(hata))
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    onceki_hook = sys.excepthook
    onceki_uyari = warnings.showwarning
    sys.excepthook = _excepthook
    warnings.showwarning = _uyari_tek_satir
    try:
        return _main(argv)
    finally:
        sys.excepthook = onceki_hook
        warnings.showwarning = onceki_uyari


def _main(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(prog="prengine")
    parser.add_argument("--version", action="version", version=f"prengine {__version__}")
    alt = parser.add_subparsers(dest="komut", required=True)

    p_norm = alt.add_parser("normalize", help="metni konuşma yazısına çevir")
    p_norm.add_argument("metin", nargs="?", default=None)
    p_norm.add_argument("--dict", dest="sozluk", metavar="DOSYA", default=None)

    p_ipa = alt.add_parser("ipa", help="IPA çıktısı")
    p_ipa.add_argument("metin", nargs="?", default=None)
    p_ipa.add_argument("--no-stress", action="store_true", help="vurgu işaretini kapat")
    p_ipa.add_argument("--dict", dest="sozluk", metavar="DOSYA", default=None)

    p_prep = alt.add_parser("prepare", help="modele özel metin üret")
    p_prep.add_argument("metin", nargs="?", default=None)
    p_prep.add_argument("--profile", required=True, help="profil adı (ör. piper)")
    p_prep.add_argument("--dict", dest="sozluk", metavar="DOSYA", default=None)
    p_prep.add_argument("--strict", action="store_true", help="tanınmayan sembolde hata ver")

    p_chunk = alt.add_parser("chunk", help="metni uzunluk sınırına göre böl")
    p_chunk.add_argument("metin", nargs="?", default=None)
    p_chunk.add_argument("--max-chars", type=int, default=250, metavar="N")

    p_ses = alt.add_parser("standardize", help="ses kaydını veri seti standardına getir")
    p_ses.add_argument("girdi", metavar="GİRDİ")
    p_ses.add_argument("cikti", metavar="ÇIKTI")
    p_ses.add_argument("--sample-rate", type=int, default=24000, metavar="HZ")
    p_ses.add_argument("--loudness", type=float, default=-23, metavar="LUFS")

    p_bol = alt.add_parser("split", help="uzun kaydı eğitim parçalarına böl")
    p_bol.add_argument("girdi", metavar="GİRDİ")
    p_bol.add_argument("klasor", metavar="KLASÖR")
    p_bol.add_argument("--min-sec", type=float, default=2, metavar="SN")
    p_bol.add_argument("--max-sec", type=float, default=12, metavar="SN")
    p_bol.add_argument("--sample-rate", type=int, default=24000, metavar="HZ")
    p_bol.add_argument("--loudness", type=float, default=-23, metavar="LUFS")
    p_bol.add_argument("--model", metavar="MODEL_YOLU", default=None)
    p_bol.add_argument("--threads", type=int, default=4, metavar="N")

    p_dok = alt.add_parser("transcribe", help="ses parçalarını yerel modelle yazıya dök")
    p_dok.add_argument("klasor", metavar="KLASÖR")
    p_dok.add_argument("--model", required=True, metavar="MODEL_YOLU")
    p_dok.add_argument("--threads", type=int, default=4, metavar="N")
    p_dok.add_argument("--dict", dest="sozluk", metavar="DOSYA", default=None)

    p_defter = alt.add_parser("manifest", help="ses parçalarını yazılarıyla kayıt defterinde topla")
    p_defter.add_argument("klasor", metavar="KLASÖR")
    p_defter.add_argument("--dict", dest="sozluk", metavar="DOSYA", default=None)

    p_kontrol = alt.add_parser("check", help="yazısı sese uymayan parçaları listele")
    p_kontrol.add_argument("klasor", metavar="KLASÖR")
    p_kontrol.add_argument("--dict", dest="sozluk", metavar="DOSYA", default=None)

    p_aktar = alt.add_parser("export", help="parçalardan modele özel eğitim verisi üret")
    p_aktar.add_argument("klasor", metavar="KLASÖR")
    p_aktar.add_argument("cikti", metavar="ÇIKTI")
    p_aktar.add_argument("--profile", required=True, help="profil adı (ör. piper)")
    p_aktar.add_argument("--format", dest="bicim", default=None, metavar="BİÇİM")
    p_aktar.add_argument("--dict", dest="sozluk", metavar="DOSYA", default=None)

    p_kur = alt.add_parser("build", help="ham kayıttan eğitim klasörüne bütün adımları çalıştır")
    p_kur.add_argument("kayitlar", metavar="KAYITLAR", help="tek kayıt ya da klasör")
    p_kur.add_argument("cikti", metavar="ÇIKTI")
    p_kur.add_argument("--profile", required=True, help="profil adı (ör. kokoro)")
    p_kur.add_argument("--format", dest="bicim", default=None, metavar="BİÇİM")
    p_kur.add_argument("--model", metavar="MODEL_YOLU", default=None)
    p_kur.add_argument("--threads", type=int, default=4, metavar="N")
    p_kur.add_argument("--min-sec", type=float, default=None, metavar="SN")
    p_kur.add_argument("--max-sec", type=float, default=None, metavar="SN")
    p_kur.add_argument("--dict", dest="sozluk", metavar="DOSYA", default=None)

    arg = parser.parse_args(argv)

    sozluk: Mapping[str, str] | None = None
    if getattr(arg, "sozluk", None):
        try:
            sozluk = _sozluk_yukle(arg.sozluk)
        except (ValueError, TypeError, FileNotFoundError, OSError) as hata:
            _stderr_hata(str(hata))
            return 2

    if arg.komut == "normalize":

        def norm_bir(metin: str) -> str:
            return normalize_text(metin, custom_dict=sozluk)

        if arg.metin is None:
            return _satirlari_isle(norm_bir)
        try:
            sys.stdout.write(norm_bir(arg.metin) + "\n")
        except (ValueError, TypeError) as hata:
            _stderr_hata(str(hata))
            return 2
        return 0

    if arg.komut == "ipa":
        stress = not arg.no_stress

        def ipa_bir(metin: str) -> str:
            return to_ipa(metin, stress=stress, custom_dict=sozluk)

        if arg.metin is None:
            return _satirlari_isle(ipa_bir)
        try:
            sys.stdout.write(ipa_bir(arg.metin) + "\n")
        except (ValueError, TypeError) as hata:
            _stderr_hata(str(hata))
            return 2
        return 0

    if arg.komut == "prepare":

        def hazirla_bir(metin: str) -> str:
            return prepare(
                metin,
                arg.profile,
                custom_dict=sozluk,
                strict=arg.strict,
            )

        if arg.metin is None:
            return _satirlari_isle(hazirla_bir)
        try:
            sys.stdout.write(hazirla_bir(arg.metin) + "\n")
        except (ValueError, TypeError) as hata:
            _stderr_hata(str(hata))
            return 2
        return 0

    if arg.komut == "chunk":
        try:
            if arg.metin is None:
                metin = sys.stdin.read()
            else:
                metin = arg.metin
            for parca in chunk_text(metin, arg.max_chars):
                sys.stdout.write(parca + "\n")
        except (ValueError, TypeError) as hata:
            _stderr_hata(str(hata))
            return 2
        return 0

    if arg.komut == "standardize":

        def _standardize() -> int:
            from prengine.audio import save_wav, standardize_audio

            girdi = Path(arg.girdi).resolve()
            cikti = Path(arg.cikti).resolve()
            if girdi == cikti:
                ad = girdi.name
                _stderr_hata(
                    f"{ad}: girdi ve çıktı aynı dosya. Kaydın üzerine yazılmaz; "
                    "çıktı için başka bir dosya adı verin."
                )
                return 2
            try:
                ses = standardize_audio(
                    girdi,
                    sample_rate=arg.sample_rate,
                    loudness=arg.loudness,
                )
            except (ValueError, TypeError, FileNotFoundError) as hata:
                _stderr_hata(str(hata))
                return 2
            if _wav_kaydet(save_wav, ses, cikti) != 0:
                return 2
            sys.stdout.write(
                f"{cikti.name}: {_sure_metni(ses.duration)} sn, {ses.sample_rate} Hz\n"
            )
            return 0

        return _ses_calistir(_standardize)

    if arg.komut == "split":

        def _split() -> int:
            from prengine.audio import (
                load_transcriber,
                save_wav,
                segment_audio,
                segment_by_sentence,
                standardize_audio,
            )
            girdi = Path(arg.girdi).resolve()
            klasor = Path(arg.klasor).resolve()
            model_yolu = arg.model
            if model_yolu is not None:
                sys.stdout.write(_STT_BILGI + "\n")
                try:
                    dok = load_transcriber(model_yolu, threads=arg.threads)
                except (ValueError, TypeError, FileNotFoundError, ImportError, OSError) as hata:
                    return _model_hatasi(hata)

            try:
                ses = standardize_audio(
                    girdi,
                    sample_rate=arg.sample_rate,
                    loudness=arg.loudness,
                )
            except (ValueError, TypeError, FileNotFoundError) as hata:
                _stderr_hata(str(hata))
                return 2
            try:
                if model_yolu is not None:
                    parcalar = segment_by_sentence(
                        ses,
                        dok,
                        min_sec=arg.min_sec,
                        max_sec=arg.max_sec,
                    )
                else:
                    parcalar = segment_audio(
                        ses,
                        min_sec=arg.min_sec,
                        max_sec=arg.max_sec,
                    )
            except (ValueError, TypeError) as hata:
                _stderr_hata(str(hata))
                return 2

            kaydedilen = [p for p in parcalar if not p.reason]
            if not kaydedilen:
                if parcalar:
                    _stderr_hata(
                        f"{girdi.name}: bütün parçalar elendi, hiç parça yazılmadı. "
                        "min_sec ve max_sec değerlerini ya da kaynak kaydı gözden geçirin."
                    )
                return 2

            kok = girdi.stem
            erisim = _cikti_klasoru_hatasi(klasor)
            if erisim is not None:
                _stderr_hata(erisim)
                return 2
            for no in range(1, len(kaydedilen) + 1):
                hedef = klasor / f"{kok}_{no:04d}.wav"
                var, izin = _dosya_var_mi(hedef)
                if izin is not None:
                    _stderr_hata(izin)
                    return 2
                if var:
                    _stderr_hata(
                        f"{hedef.name}: çıktı klasöründe bu dosya adı zaten var. "
                        "Başka bir klasör verin; mevcut parçaların üzerine yazılmaz."
                    )
                    return 2
                hedef_txt = hedef.with_suffix(".txt")
                var, izin = _dosya_var_mi(hedef_txt)
                if izin is not None:
                    _stderr_hata(izin)
                    return 2
                if var:
                    _stderr_hata(
                        f"{hedef_txt.name}: çıktı klasöründe bu dosya adı zaten var. "
                        "Başka bir klasör verin; mevcut parçaların üzerine yazılmaz."
                    )
                    return 2

            klasor_hata = _klasor_olustur(klasor)
            if klasor_hata is not None:
                _stderr_hata(klasor_hata)
                return 2
            elenen_sure = 0.0
            numara = 0
            cumle_sayisi = 0
            model_texts: dict[str, str] = {}
            for parca in parcalar:
                if parca.reason:
                    elenen_sure += parca.duration
                    aralik = f"{_zaman_damgasi(parca.start)}-{_zaman_damgasi(parca.end)}"
                    sys.stdout.write(f"elendi {aralik}: {parca.reason}\n")
                else:
                    numara += 1
                    yol = klasor / f"{kok}_{numara:04d}.wav"
                    if _wav_kaydet(save_wav, parca.audio, yol) != 0:
                        return 2
                    if model_yolu is not None:
                        if _txt_kaydet(parca.text, yol.with_suffix(".txt")) != 0:
                            return 2
                        model_texts[yol.stem] = parca.text
                        if parca.sentence:
                            cumle_sayisi += 1

            if model_yolu is not None:
                _, defter_kod = _defter_kur(klasor, model_texts=model_texts)
                if defter_kod != 0:
                    return defter_kod

            kaydedilen_sure = sum(p.duration for p in kaydedilen)
            elenen_adet = len(parcalar) - len(kaydedilen)
            ozet = (
                f"{girdi.name}: {len(kaydedilen)} parça, {_sure_uzun(kaydedilen_sure)}"
            )
            if elenen_adet:
                ozet += f"; {elenen_adet} parça elendi, {_sure_uzun(elenen_sure)}"
            if model_yolu is not None:
                ozet += f"; {cumle_sayisi} parça cümle sonunda bitiyor"
            sys.stdout.write(ozet + "\n")
            return 0

        return _ses_calistir(_split)

    if arg.komut == "transcribe":

        def _transcribe() -> int:
            from prengine.audio import load_transcriber, standardize_audio
            from prengine.manifest import build_manifest, find_audio

            klasor = Path(arg.klasor).resolve()
            sys.stdout.write(_STT_BILGI + "\n")
            try:
                dok = load_transcriber(arg.model, threads=arg.threads)
            except (ValueError, TypeError, FileNotFoundError, ImportError, OSError) as hata:
                return _model_hatasi(hata)

            try:
                sesler = find_audio(klasor)
            except (ValueError, TypeError, FileNotFoundError) as hata:
                _stderr_hata(str(hata))
                return 2

            model_texts: dict[str, str] = {}
            dokuldu = 0
            zaten = 0
            atlandi = 0
            okunamayan = 0
            for yol in sesler:
                txt_yolu = yol.with_suffix(".txt")
                if txt_yolu.is_file():
                    zaten += 1
                    continue
                try:
                    ses = standardize_audio(yol, 16000)
                except (ValueError, TypeError, FileNotFoundError, OSError) as hata:
                    if isinstance(hata, OSError) and _disk_dolu(hata):
                        _stderr_hata(_ses_dosyasi_hatasi(yol.name, hata))
                        return 2
                    _stderr_hata(_ses_dosyasi_hatasi(yol.name, hata))
                    atlandi += 1
                    okunamayan += 1
                    continue
                try:
                    yazi = dok(ses)
                except ValueError as hata:
                    mesaj = str(hata)
                    _stderr_hata(mesaj)
                    atlandi += 1
                    if not _model_suresi_asimi(mesaj):
                        okunamayan += 1
                    continue
                if not yazi.strip():
                    sys.stdout.write(f"yazı çıkmadı: {yol.name}\n")
                    continue
                anahtar = yol.relative_to(klasor).with_suffix("").as_posix()
                model_texts[anahtar] = yazi
                if _txt_kaydet(yazi, txt_yolu) != 0:
                    return 2
                dokuldu += 1

            _, defter_kod = _defter_kur(
                klasor, custom_dict=sozluk, model_texts=model_texts
            )

            ozet = (
                f"{_ozet_klasor_adi(klasor)}: {len(sesler)} ses; "
                f"{dokuldu} yazıya döküldü, {zaten} zaten yazılıydı"
            )
            if atlandi:
                ozet += f"; {atlandi} atlandı"
            sys.stdout.write(ozet + "\n")
            if defter_kod != 0:
                return defter_kod
            return 2 if okunamayan else 0

        return _ses_calistir(_transcribe)

    if arg.komut == "manifest":
        klasor = Path(arg.klasor).resolve()
        kayitlar, defter_kod = _defter_kur(klasor, custom_dict=sozluk)
        if defter_kod != 0:
            return defter_kod

        for satir in kayitlar:
            if not satir.text:
                sys.stdout.write(f"yazısı yok: {Path(satir.audio).name}\n")

        yazili = sum(1 for satir in kayitlar if satir.text)
        yazisiz = len(kayitlar) - yazili
        toplam_sure = sum(satir.duration for satir in kayitlar)
        sys.stdout.write(
            f"{_ozet_klasor_adi(klasor)}: {len(kayitlar)} ses, {_sure_uzun(toplam_sure)}; "
            f"{yazili} yazılı, {yazisiz} yazısız\n"
        )
        return 0

    if arg.komut == "check":
        from prengine.quality import DROP, REVIEW_NAME, review

        klasor = Path(arg.klasor).resolve()
        kayitlar, defter_kod = _defter_kur(klasor, custom_dict=sozluk)
        if defter_kod != 0:
            return defter_kod
        try:
            denetim = review(klasor, kayitlar)
        except ValueError as hata:
            _stderr_hata(str(hata))
            return 2
        except OSError as hata:
            neden = "disk dolu" if _disk_dolu(hata) else "dosyaya erişilemedi"
            _stderr_hata(
                f"{REVIEW_NAME}: okunamadı ya da yazılamadı, {neden}. Dosya başka bir "
                "programda açıksa kapatın; klasör iznini ve disk alanını kontrol edin."
            )
            return 2

        bekleyen = [d for d in denetim if d.reasons and not d.decision]
        for d in bekleyen:
            sys.stdout.write(f"{d.id} ({_sure_metni(d.duration)} sn): {'; '.join(d.reasons)}\n")
        atilan = sum(1 for d in denetim if d.decision == DROP)
        ozet = f"{_ozet_klasor_adi(klasor)}: {len(denetim)} parça; {len(bekleyen)} şüpheli"
        if atilan:
            ozet += f", {atilan} atılacak"
        sys.stdout.write(f"{ozet}, {sum(d.usable for d in denetim)} kullanılabilir\n")
        if bekleyen:
            sys.stdout.write(
                f"Hiçbir şey silinmedi. Parçaları dinleyin; yazıyı .txt dosyasında düzeltin ya da "
                f'{REVIEW_NAME} dosyasında karar sütununa "tut" veya "at" yazın.\n'
            )
        return 0

    if arg.komut == "export":
        from prengine.export import export_dataset

        try:
            sonuc = export_dataset(
                arg.klasor, arg.cikti, arg.profile, format=arg.bicim, custom_dict=sozluk
            )
        except (ValueError, TypeError, FileNotFoundError, ImportError) as hata:
            _stderr_hata(str(hata))
            return 2
        except OSError as hata:
            _stderr_hata(_veri_seti_hatasi(hata, arg.cikti))
            return 2

        for ad, neden in sonuc.skipped:
            sys.stdout.write(f"alınmadı {ad}: {neden}\n")
        ozet = (
            f"{sonuc.folder.name} ({sonuc.format}): {len(sonuc.train)} eğitim, "
            f"{len(sonuc.validation)} doğrulama parçası, {_sure_uzun(sonuc.duration)}"
        )
        if sonuc.skipped:
            ozet += f"; {len(sonuc.skipped)} parça alınmadı"
        sys.stdout.write(ozet + "\n")
        return 0

    if arg.komut == "build":
        from prengine.pipeline import build_dataset

        def _build() -> int:
            try:
                dok = None
                if arg.model is not None:
                    from prengine.audio import load_transcriber

                    sys.stdout.write(_STT_BILGI + "\n")
                    dok = load_transcriber(arg.model, threads=arg.threads)
                sonuc = build_dataset(
                    arg.kayitlar,
                    arg.cikti,
                    arg.profile,
                    transcribe=dok,
                    format=arg.bicim,
                    custom_dict=sozluk,
                    min_sec=arg.min_sec,
                    max_sec=arg.max_sec,
                    progress=lambda satir: print(satir, flush=True),
                )
            except (ValueError, TypeError, FileNotFoundError, ImportError) as hata:
                _stderr_hata(str(hata))
                return 2
            except OSError as hata:
                _stderr_hata(_veri_seti_hatasi(hata, arg.cikti))
                return 2
            except KeyboardInterrupt:
                _stderr_hata(
                    "durduruldu. Aynı komut yeniden çalıştırılınca biten kayıtlar atlanır."
                )
                return 130

            ad = sonuc.folder.name
            if sonuc.untranscribed:
                sys.stdout.write(
                    f"{sonuc.untranscribed} parçanın yazısı yok: --model verin ya da "
                    f"{ad}/parcalar içinde her sesin yanına aynı adlı .txt koyun, "
                    "sonra aynı komutu yeniden çalıştırın\n"
                )
            if sonuc.suspicious:
                sys.stdout.write(
                    f"{sonuc.suspicious} parça alınmadı, nedenleri {ad}/parcalar/kontrol.tsv "
                    "dosyasında\n"
                )
            if sonuc.export is None:
                _stderr_hata(
                    f"{ad}: kullanılabilir parça yok, veri seti yazılmadı. "
                    f"Ayrıntı {ad}/rapor.md dosyasında."
                )
                return 2
            veri = sonuc.export
            sys.stdout.write(
                f"{ad}/{veri.folder.name} ({veri.format}): {len(veri.train)} eğitim, "
                f"{len(veri.validation)} doğrulama parçası, {_sure_uzun(veri.duration)}; "
                f"rapor: {ad}/rapor.md\n"
            )
            return 2 if any(k.error for k in sonuc.recordings) else 0

        return _ses_calistir(_build)

    _stderr_hata("bilinmeyen komut")
    return 2


if __name__ == "__main__":
    sys.exit(main())