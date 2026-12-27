"""prengine komut satırı."""

from __future__ import annotations

import argparse
import sys

from prengine import __version__, normalize_text, prepare, to_ipa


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

    p_ipa = alt.add_parser("ipa", help="IPA çıktısı")
    p_ipa.add_argument("metin", nargs="?", default=None)
    p_ipa.add_argument("--no-stress", action="store_true", help="vurgu işaretini kapat")

    p_prep = alt.add_parser("prepare", help="modele özel metin üret")
    p_prep.add_argument("metin", nargs="?", default=None)
    p_prep.add_argument("--profile", required=True, help="profil adı (ör. piper)")

    arg = parser.parse_args(argv)

    if arg.komut == "normalize":
        if arg.metin is None:
            return _satirlari_isle(normalize_text)
        try:
            sys.stdout.write(normalize_text(arg.metin) + "\n")
        except (ValueError, TypeError) as hata:
            _stderr_hata(str(hata))
            return 2
        return 0

    if arg.komut == "ipa":
        stress = not arg.no_stress

        def ipa_bir(metin: str) -> str:
            return to_ipa(metin, stress=stress)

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
            return prepare(metin, arg.profile)

        if arg.metin is None:
            return _satirlari_isle(hazirla_bir)
        try:
            sys.stdout.write(hazirla_bir(arg.metin) + "\n")
        except (ValueError, TypeError) as hata:
            _stderr_hata(str(hata))
            return 2
        return 0

    _stderr_hata("bilinmeyen komut")
    return 2


if __name__ == "__main__":
    sys.exit(main())