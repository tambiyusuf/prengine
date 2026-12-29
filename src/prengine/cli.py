"""prengine komut satırı."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping
from pathlib import Path

from prengine import __version__, chunk_text, normalize_text, prepare, to_ipa


def _stderr_hata(mesaj: str) -> None:
    sys.stderr.write(mesaj.rstrip("\n") + "\n")


def _excepthook(exc_type, exc, _tb) -> None:  # noqa: ANN001
    if exc_type is KeyboardInterrupt:
        sys.exit(130)
    if isinstance(exc, (ValueError, TypeError)):
        _stderr_hata(str(exc))
        sys.exit(2)
    if exc is not None:
        _stderr_hata(str(exc))
        sys.exit(2)


def _sozluk_yukle(yol: str) -> dict[str, str]:
    out: dict[str, str] = {}
    with Path(yol).open(encoding="utf-8", newline="") as f:
        for satir_no, satir in enumerate(f, 1):
            satir = satir.rstrip("\n\r")
            if not satir.strip():
                continue
            if "\t" not in satir:
                raise ValueError(f"sözlük dosyası satır {satir_no}: sekme yok")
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
    onceki = sys.excepthook
    sys.excepthook = _excepthook
    try:
        return _main(argv)
    finally:
        sys.excepthook = onceki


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

    arg = parser.parse_args(argv)

    sozluk: Mapping[str, str] | None = None
    if getattr(arg, "sozluk", None):
        try:
            sozluk = _sozluk_yukle(arg.sozluk)
        except (ValueError, TypeError, OSError) as hata:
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

    _stderr_hata("bilinmeyen komut")
    return 2


if __name__ == "__main__":
    sys.exit(main())