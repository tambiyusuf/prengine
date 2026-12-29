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
    if hata.errno == errno.ENOSPC:
        return f"{ad}: disk dolu, WAV yazılamadı. Boş alan açıp yeniden deneyin."
    return (
        f"{ad}: çıktı dosyası yazılamadı ({hata}). Yolu, izinleri ve disk alanını kontrol edin."
    )


def _ses_uyarilari_ac() -> logging.Handler:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(message)s"))
    kayit = logging.getLogger("prengine.audio.standardize")
    kayit.addHandler(handler)
    kayit.setLevel(logging.WARNING)
    return handler


def _ses_uyarilari_kapat(handler: logging.Handler) -> None:
    kayit = logging.getLogger("prengine.audio.standardize")
    kayit.removeHandler(handler)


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
        try:
            from prengine.audio import save_wav, standardize_audio
        except ImportError as hata:
            _stderr_hata(str(hata))
            return 2

        girdi = Path(arg.girdi).resolve()
        cikti = Path(arg.cikti).resolve()
        if girdi == cikti:
            ad = girdi.name
            _stderr_hata(
                f"{ad}: girdi ve çıktı aynı dosya. Kaydın üzerine yazılmaz; "
                "çıktı için başka bir dosya adı verin."
            )
            return 2

        uyari = _ses_uyarilari_ac()
        try:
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
                save_wav(ses, cikti)
            except OSError as hata:
                _stderr_hata(_wav_yazma_hatasi(hata, cikti))
                return 2
        finally:
            _ses_uyarilari_kapat(uyari)

        sys.stdout.write(
            f"{cikti.name}: {_sure_metni(ses.duration)} sn, {ses.sample_rate} Hz\n"
        )
        return 0

    _stderr_hata("bilinmeyen komut")
    return 2


if __name__ == "__main__":
    sys.exit(main())