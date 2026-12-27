"""Görev 02: harften sese kuralları."""

from prengine.text import to_ipa, word_to_phones
from prengine.text.g2p import phones_to_string

_SCRIPT_G = "\N{LATIN SMALL LETTER SCRIPT G}"
_LENGTH = "\N{MODIFIER LETTER TRIANGULAR COLON}"
_LATIN_G = "\N{LATIN SMALL LETTER G}"


def test_unlu_cevirimi():
    assert word_to_phones("kasa") == ["k", "a", "s", "a"]
    assert word_to_phones("güneş") == ["ɟ", "y", "n", "e", "ʃ"]


def test_kalin_k_yumuşak_k():
    assert word_to_phones("okul") == ["o", "k", "u", "l"]
    assert word_to_phones("belki") == ["b", "e", "l", "c", "i"]
    assert word_to_phones("kitap") == ["c", "i", "t", "a", "p"]
    assert word_to_phones("ekmek") == ["e", "c", "m", "e", "c"]


def test_kalin_g_ince_g():
    assert word_to_phones("gaga") == ["ɡ", "a", "ɡ", "a"]
    assert word_to_phones("karga") == ["k", "a", "ɾ", "ɡ", "a"]
    assert word_to_phones("göz") == ["ɟ", "œ", "z"]
    assert word_to_phones("güzel") == ["ɟ", "y", "z", "e", "l"]


def test_cikti_klavye_g_icermez():
    for word in ("gaga", "karga", "göz", "güzel", "geldi", "yağmur"):
        metin = phones_to_string(word_to_phones(word))
        assert _LATIN_G not in metin


def test_sapka_k_g_inceltir_uzatmaz():
    assert word_to_phones("kâr") == ["c", "a", "ɾ"]
    assert word_to_phones("mahkûm") == ["m", "a", "h", "c", "u", "m"]
    assert word_to_phones("kâğıt") == ["c", "a" + _LENGTH, "ɯ", "t"]


def test_gh_hece_sonu_ve_basi():
    assert word_to_phones("dağ") == ["d", "a" + _LENGTH]
    assert word_to_phones("değil") == ["d", "e", "i", "l"]
    assert word_to_phones("ağır") == ["a", "ɯ", "ɾ"]
    assert word_to_phones("eğer") == ["e", "e", "ɾ"]
    assert word_to_phones("soğuk") == ["s", "o", "u", "k"]
    assert word_to_phones("düğün") == ["d", "y", "y", "n"]
    assert word_to_phones("sığ") == ["s", "ɯ" + _LENGTH]
    assert word_to_phones("çiğ") == ["tʃ", "i" + _LENGTH]
    assert word_to_phones("yağmur") == ["j", "a" + _LENGTH, "m", "u", "ɾ"]
    assert word_to_phones("öğretmen") == ["œ" + _LENGTH, "ɾ", "e", "t", "m", "e", "n"]


def test_yabanci_harfler():
    assert word_to_phones("q") == ["k"]
    assert word_to_phones("wax") == ["v", "a", "ks"]


def test_unsuzsuz_hece():
    assert word_to_phones("TBMM") == ["t", "b", "m", "m"]


def test_bilinmeyen_harf_oldugu_gibi():
    assert word_to_phones("café") == ["dʒ", "a", "f", "é"]


def test_unicode_fonem_kodlari():
    gaga = phones_to_string(word_to_phones("gaga"))
    assert _SCRIPT_G in gaga
    dag = phones_to_string(word_to_phones("dağ"))
    assert _LENGTH in dag


def test_to_ipa_bosluk_ve_noktalama():
    assert to_ipa("Kitap.", stress=False) == "citap."
    assert to_ipa("Saat 14:30.", stress=False) == "saat on dœɾt otuz."


def test_to_ipa_stress_isareti():
    stress = "\u02c8"
    assert stress in to_ipa("masa", stress=True)
    assert to_ipa("masa", stress=False) == "masa"


def test_long_ve_lengthen_ayni_kokte():
    _LENGTH = "\N{MODIFIER LETTER TRIANGULAR COLON}"
    joined = phones_to_string(word_to_phones("kanunu"))
    assert _LENGTH + _LENGTH not in joined
    assert joined == "ka" + _LENGTH + "nu" + _LENGTH + "nu"