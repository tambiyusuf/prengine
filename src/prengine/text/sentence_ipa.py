"""Cümle düzeyinde IPA; normalizasyon ve noktalama bir arada."""

from __future__ import annotations

import logging
import re
import unicodedata
from collections.abc import Mapping

from prengine.text.custom import apply_custom
from prengine.text.foreign import fold_letters
from prengine.text.g2p import phones_to_string, syllable_phones
from prengine.text.lexicon import apply_spelling
from prengine.text.normalize import normalize_text
from prengine.text.stress import stressed_syllable
from prengine.text.tokens import Token, lower_tr, prepare_text, tokenize

_log = logging.getLogger(__name__)

_OUT_PUNCT = frozenset(",.?!…:;")
_BOUNDARY_PUNCT = frozenset(".?!…")
_CLITIC_EXACT = frozenset(
    {"mi", "mı", "mu", "mü", "de", "da", "ki", "ile", "bile", "ise"}
)
_MI_CLITIC = re.compile(
    r"^m[ıiuü]"
    r"(?:sin|sın|sun|sün|siniz|sınız|sunuz|sünüz|"
    r"yim|yım|yum|yüm|yiz|yız|yuz|yüz|"
    r"du|dı|di|dü|dur|dır|dir|dür|"
    r"ydi|ydı|ydu|ydü|muş|mış|muş|müş|"
    r"ymiş|ymış|ymuş|ymüş)?$"
)


def _is_sentence_clitic(word: str) -> bool:
    lw = lower_tr(word).replace("'", "")
    if lw in _CLITIC_EXACT:
        return True
    return bool(_MI_CLITIC.fullmatch(lw))


def _word_to_ipa(word: str, *, stress: bool) -> str:
    chunks = syllable_phones(word)
    if not chunks:
        return ""
    if not stress:
        flat = [p for syl in chunks for p in syl]
        return phones_to_string(flat)
    idx = stressed_syllable(apply_spelling(word))
    parts: list[str] = []
    for i, syl in enumerate(chunks):
        if i == idx:
            parts.append("ˈ")
        parts.extend(syl)
    return phones_to_string(parts)


def _warn_skip(tok: Token, raw: str) -> None:
    goster = tok.text if tok.text else repr(raw[tok.start : tok.end])
    _log.warning("tanınmayan işaret atlandı: %s", goster)


def _looks_like_emoji(ch: str) -> bool:
    if len(ch) != 1:
        return False
    cat = unicodedata.category(ch)
    if cat in ("So", "Sk", "Sm"):
        return True
    o = ord(ch)
    return 0x1F300 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF


def to_ipa(
    text: str,
    stress: bool = True,
    *,
    normalized: bool = False,
    custom_dict: Mapping[str, str] | None = None,
) -> str:
    from prengine.text.errors import require_custom_dict, require_text

    text = require_text(text, what="to_ipa")
    require_custom_dict(custom_dict, what="to_ipa")
    if not text:
        return ""

    # okunuş sözlüğü normalize_text içinde uygulanır, hazır metinde burada
    if normalized:
        metin = apply_custom(text, custom_dict)
    else:
        metin = normalize_text(text, custom_dict=custom_dict)
    metin = fold_letters(metin)
    if not metin.strip():
        return ""

    hazir = prepare_text(metin)
    parcalar = tokenize(metin)
    if not parcalar:
        return ""

    bolumler: list[str] = []
    sinir = True

    for p in parcalar:
        if p.kind == "word":
            vurgulu = stress and not (_is_sentence_clitic(p.text) and not sinir)
            parca = _word_to_ipa(p.text, stress=vurgulu)
            if bolumler:
                bolumler.append(" ")
            bolumler.append(parca)
            sinir = False
            continue

        if p.kind == "punct" and p.text in _OUT_PUNCT:
            if bolumler:
                if bolumler[-1] == " ":
                    bolumler.pop()
                bolumler[-1] += p.text
            if p.text in _BOUNDARY_PUNCT:
                sinir = True
            elif p.text in ":;":
                sinir = True
            continue

        if p.kind == "punct":
            continue

        if p.kind == "symbol" or (len(p.text) == 1 and _looks_like_emoji(p.text)):
            _warn_skip(p, hazir)
            continue

        if p.kind == "number":
            # normalize atlamış veya yakalanmamış rakam
            _warn_skip(p, hazir)
            continue

        _warn_skip(p, hazir)

    sonuc = "".join(bolumler)
    if not stress:
        sonuc = sonuc.replace("ˈ", "")
    return sonuc
