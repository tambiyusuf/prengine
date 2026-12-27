"""Görev 06 A: şapkasız yazım ve istisna kökleri."""

from __future__ import annotations

import csv
from importlib.resources import files

from prengine.text import to_ipa
from prengine.text.lexicon import apply_spelling, find_root
from prengine.text.tokens import lower_tr

_DATA = files("prengine.text").joinpath("data")
_STRESS = "\u02c8"
_LENGTH = "\N{MODIFIER LETTER TRIANGULAR COLON}"


def _oku_spelling() -> list[dict[str, str]]:
    with (_DATA / "spelling.tsv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def _oku_exception_roots() -> set[str]:
    with (_DATA / "exceptions.tsv").open(encoding="utf-8", newline="") as f:
        return {row["root"].strip() for row in csv.DictReader(f, delimiter="\t")}


def test_spelling_tsv_butunluk():
    kokler = _oku_exception_roots()
    gorulen: set[str] = set()
    for satir in _oku_spelling():
        plain = satir["plain"].strip()
        root = satir["root"].strip()
        assert plain not in gorulen, f"tekrar eden plain: {plain!r}"
        gorulen.add(plain)
        assert root in kokler, f"root exceptions.tsv içinde yok: {root!r}"


def test_apply_spelling_ekli():
    assert apply_spelling("rüzgarı").startswith("rüzgâr")
    hit = find_root("mekanında")
    assert hit is not None
    assert hit[0] == "mekân"


def test_to_ipa_sapkali_yazimlar():
    assert to_ipa("kağıt", stress=True) == "c" + "a" + _LENGTH + _STRESS + "ɯt"
    assert to_ipa("hikaye", stress=True) == "hic" + "a" + _LENGTH + _STRESS + "je"
    assert (
        to_ipa("rüzgarı", stress=True)
        == "ɾyzɟ" + "a" + _LENGTH + _STRESS + "ɾɯ"
    )
    assert to_ipa("mekanda", stress=True) == "mecan" + _STRESS + "da"
    assert to_ipa("mahkum", stress=True) == "mah" + _STRESS + "cum"


def test_to_ipa_kar_ve_hala_ayri():
    assert to_ipa("kar", stress=True) == _STRESS + "kaɾ"
    assert to_ipa("kâr", stress=True) == _STRESS + "caɾ"
    assert to_ipa("hala", stress=True) == _STRESS + "hala"
    halâ = to_ipa("hâlâ", stress=True)
    assert _LENGTH in halâ


def test_to_ipa_yanlis_eslesme_yok():
    assert _STRESS + "se" in to_ipa("kaset", stress=True)
    assert to_ipa("mekanik", stress=True).index(_STRESS) > 0
    assert to_ipa("halat", stress=True) == "ha" + _STRESS + "lat"
    assert to_ipa("valiz", stress=True) == "va" + _STRESS + "liz"


def test_to_ipa_yeni_kokler():
    assert to_ipa("kamera", stress=True) == "ka" + _STRESS + "meɾa"
    assert to_ipa("mavi", stress=True) == "ma" + _LENGTH + _STRESS + "vi"
    assert to_ipa("adalet", stress=True) == "ada" + _LENGTH + _STRESS + "let"


def _bas_harf_buyuk(yazim: str) -> str:
    lw = lower_tr(yazim)
    if not lw:
        return yazim
    ilk = lw[0]
    if ilk == "i":
        buyuk = "İ"
    elif ilk == "ı":
        buyuk = "I"
    else:
        buyuk = ilk.upper()
    return buyuk + lw[1:]


def _yer_eki(yazim: str) -> str:
    for ch in reversed(lower_tr(yazim)):
        if ch in "aıou":
            return "da"
        if ch in "eiöü":
            return "de"
    return "da"


def _unlu_ek(yazim: str) -> str:
    for ch in reversed(lower_tr(yazim)):
        if ch in "aıou":
            return "ı"
        if ch in "eiöü":
            return "i"
    return "ı"


def test_spelling_tsv_to_ipa_parity():
    for satir in _oku_spelling():
        plain = satir["plain"].strip()
        root = satir["root"].strip()
        yer = _yer_eki(plain)
        unlu = _unlu_ek(plain)
        denemeler = (
            (plain, root),
            (_bas_harf_buyuk(plain), _bas_harf_buyuk(root)),
            (plain + yer, root + yer),
            (plain + unlu, root + unlu),
        )
        for bicim, kok in denemeler:
            hedef = to_ipa(kok, stress=True)
            assert to_ipa(bicim, stress=True) == hedef, (
                f"plain={plain!r} bicim={bicim!r}"
            )