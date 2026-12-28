"""Görev 09b: kök ve ek çözümlemesi."""

from __future__ import annotations

from prengine.text.morphology import analyze
from prengine.text.stress import add_stress, stressed_syllable
from prengine.text.syllables import syllabify
from prengine.text.tokens import lower_tr

_STRESS = "\u02c8"

_ANALYZE = {
    "kitaplar": ("kitap", ["lar"]),
    "evimizde": ("ev", ["imiz", "de"]),
    "kitabı": ("kitap", ["ı"]),
    "söylüyor": ("söyle", ["yor"]),
    "bekliyorlardı": ("bekle", ["yor", "lar", "dı"]),
    "yapmıyordu": ("yap", ["mı", "yor", "du"]),
    "gelecekti": ("gel", ["ecek", "ti"]),
    "arabayla": ("araba", ["yla"]),
    "güzeldi": ("güzel", ["di"]),
    "sokakta": ("sokak", ["ta"]),
}


def _sondan(word: str) -> int:
    syls = syllabify(lower_tr(word).replace("'", ""))
    return len(syls) - stressed_syllable(word)


def test_analyze_kok_ve_ek_sirasi():
    for word, (root, forms) in _ANALYZE.items():
        hit = analyze(word)
        assert hit is not None, word
        assert hit.root == root, word
        assert [word[s.start : s.end] for s in hit.segments] == forms, word


def test_morphology_vurgu_ornekleri():
    assert add_stress("güzeldir") == "gü" + _STRESS + "zeldir"
    assert add_stress("kitaptır") == "ki" + _STRESS + "taptır"
    assert add_stress("gelmiştir") == "gel" + _STRESS + "miştir"
    assert add_stress("gelecektir") == "gele" + _STRESS + "cektir"
    assert add_stress("öğrenciyim") == "öğren" + _STRESS + "ciyim"
    assert add_stress("hastayız") == "has" + _STRESS + "tayız"
    assert add_stress("evdeyim") == "ev" + _STRESS + "deyim"
    assert add_stress("hastasın") == "has" + _STRESS + "tasın"


def test_son_hecede_kalanlar():
    for w in (
        "gideyim",
        "edeyim",
        "kaldır",
        "bildir",
        "evim",
        "kitabım",
        "evimiz",
        "yarım",
        "kısım",
        "bakır",
        "çalışma",
        "temizlemek",
        "tarla",
        "masa",
    ):
        assert _sondan(w) == 1, w