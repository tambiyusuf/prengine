"""Görev 09c: çözümleyici vurgu örnekleri."""

from __future__ import annotations

from prengine.text.stress import add_stress, stressed_syllable
from prengine.text.syllables import syllabify
from prengine.text.tokens import lower_tr

_STRESS = "\u02c8"


def _sondan(word: str) -> int:
    syls = syllabify(lower_tr(word).replace("'", ""))
    return len(syls) - stressed_syllable(word)


def test_09c_ekten_once_vurgu():
    for w in (
        "gelirsin",
        "gidersin",
        "gelirim",
        "alırız",
        "alırsınız",
        "bulurdum",
        "yazardım",
        "okurduk",
        "öğrenciyim",
        "hastayız",
        "hastasın",
        "iyiyim",
        "evdeyim",
        "bilmezdi",
        "yorgundu",
    ):
        assert _sondan(w) >= 2, w


def test_09c_gelecek_eki_son_hecesi():
    assert add_stress("gidecekti") == "gide" + _STRESS + "cekti"
    assert add_stress("unutacaksın") == "unuta" + _STRESS + "caksın"
    assert add_stress("başlayacaktı") == "başlaya" + _STRESS + "caktı"


def test_09c_son_hecede_vurgu():
    for w in (
        "kararım",
        "sınırım",
        "hatırım",
        "getirdi",
        "oturdu",
        "çıkardı",
        "gelsin",
        "versin",
        "gideyim",
        "okuyayım",
        "kitabım",
    ):
        assert _sondan(w) == 1, w