"""Görev 04: istisna kök sözlüğü."""

from prengine.text.lexicon import find_root


def test_anne_icinde_an_koku_yok():
    assert find_root("anne") is not None
    assert find_root("an") is None


def test_yumusama_ve_ek_zinciri():
    hit = find_root("kitabı")
    assert hit is not None
    assert hit[0] == "kitap"
    assert hit[1] == "ı"

    hit = find_root("lokantada")
    assert hit is not None
    assert hit[0] == "lokanta"
    assert hit[1] == "da"

    hit = find_root("annemin")
    assert hit is not None
    assert hit[0] == "anne"
    assert hit[1] == "min"