"""Metin normalizasyonu: tarih, birim, sayı ve kısaltma sırası."""

from __future__ import annotations

import re
from collections.abc import Mapping

from prengine.text.abbrev_read import (
    _mixed_case_text,
    _sentence_all_upper,
    expand_abbrev_token,
    try_read_century_phrase,
    try_read_digit_letter_suffix,
    try_read_letter_hyphen_number,
    try_read_word_hyphen_number,
)
from prengine.text.custom import apply_custom
from prengine.text.datetime_read import (
    try_read_date_time,
    try_read_saat_dot,
    try_read_time_range,
)
from prengine.text.numbers import (
    _attach_suffix,
    _spell_number_body,
    _split_number_token,
    minus_at_dash,
    ordinal_dot_index,
    plus_reads_artı,
    range_extra_indices,
    spell_number_token,
    try_read_arithmetic,
    try_read_bucuk_fraction,
    try_read_colloquial_fraction,
    try_read_plus_after_number,
    try_read_slash_idiom,
)
from prengine.text.phone_read import try_read_intl_phone, try_read_phone
from prengine.text.roman import try_read_roman
from prengine.text.tokens import Token, prepare_text, tokenize
from prengine.text.units_read import try_read_money_unit
from prengine.text.web_read import read_web

_QUOTE_MAP = str.maketrans(
    {
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u00ab": '"',
        "\u00bb": '"',
    }
)
_UNICODE_FRAC = {"\u00bd": "1/2", "\u00bc": "1/4", "\u00be": "3/4"}


def _simplify(text: str) -> str:
    metin = prepare_text(text).translate(_QUOTE_MAP)
    for src, dst in _UNICODE_FRAC.items():
        metin = metin.replace(src, dst)
    metin = re.sub(r"m\s*\u00b2", " metrekare", metin, flags=re.IGNORECASE)
    metin = metin.replace("m²", " metrekare")
    metin = re.sub(r"[\"()]", " ", metin)
    metin = re.sub(r"\s+", " ", metin)
    metin = re.sub(r"\s+([.,?!:;])", r"\1", metin)
    return metin.strip()


def _try_colon_pair(
    tokens: list[Token], index: int
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "number":
        return None
    nxt = tokens[index + 1] if index + 1 < len(tokens) else None
    nxt2 = tokens[index + 2] if index + 2 < len(tokens) else None
    if nxt is None or nxt.kind != "punct" or nxt.text != ":":
        return None
    if nxt2 is None or nxt2.kind != "number":
        return None
    left_body, left_tail = _split_number_token(tok.text)
    right_body, _ = _split_number_token(nxt2.text)
    spoken = (
        f"{_spell_number_body(left_body)} {_spell_number_body(right_body)}"
    )
    return _attach_suffix(spoken, left_tail), {index, index + 1, index + 2}


def normalize_text(
    text: str, *, custom_dict: Mapping[str, str] | None = None
) -> str:
    from prengine.text.errors import require_custom_dict, require_text

    text = require_text(text, what="normalize_text")
    require_custom_dict(custom_dict, what="normalize_text")
    if not text:
        return text

    simplified = _simplify(read_web(apply_custom(text, custom_dict)))
    if not simplified:
        return simplified

    prepared = simplified
    tokens = tokenize(simplified)
    if not tokens:
        return simplified

    all_upper = _sentence_all_upper(tokens)
    mixed = _mixed_case_text(tokens)
    skip: set[int] = set()
    parts: list[str] = []
    pos = 0
    i = 0

    while i < len(tokens):
        if i in skip:
            i += 1
            continue

        tok = tokens[i]
        parts.append(prepared[pos : tok.start])
        handled: tuple[str, set[int]] | None = None

        if handled is None and tok.kind == "word":
            handled = try_read_letter_hyphen_number(tokens, i)

        if handled is None and tok.kind == "word":
            handled = try_read_word_hyphen_number(tokens, i)

        if (
            handled is None
            and tok.kind == "symbol"
            and tok.text == "+"
        ):
            handled = try_read_intl_phone(tokens, i)

        if (
            handled is None
            and tok.kind == "symbol"
            and tok.text == "+"
            and plus_reads_artı(tokens, i, prepared)
        ):
            num = tokens[i + 1]
            body, tail = _split_number_token(num.text)
            spoken = "artı " + _attach_suffix(_spell_number_body(body), tail)
            handled = spoken, {i, i + 1}

        if (
            handled is None
            and tok.kind == "punct"
            and tok.text == "-"
            and i + 1 < len(tokens)
            and tokens[i + 1].kind == "number"
            and minus_at_dash(tokens, i, prepared)
        ):
            unit = try_read_money_unit(
                tokens, i + 1, prepared, minus_index=i
            )
            if unit is not None:
                handled = unit
            else:
                num = tokens[i + 1]
                body, tail = _split_number_token(num.text)
                spoken = "eksi " + _attach_suffix(
                    _spell_number_body(body), tail
                )
                handled = spoken, {i, i + 1}

        if handled is None and tok.kind == "number":
            handled = try_read_plus_after_number(tokens, i)

        if handled is None and tok.kind == "number":
            handled = try_read_time_range(tokens, i)

        if handled is None and tok.kind == "number":
            handled = try_read_saat_dot(tokens, i)

        if handled is None and tok.kind == "number":
            handled = try_read_phone(tokens, i, prepared)

        if handled is None and tok.kind == "number":
            body, tail = _split_number_token(tok.text)
            dt = try_read_date_time(body, tail)
            if dt is not None:
                handled = dt, {i}

        if handled is None and tok.kind == "number":
            handled = try_read_money_unit(tokens, i, prepared)

        if handled is None and tok.kind == "number":
            handled = try_read_digit_letter_suffix(tokens, i)

        if handled is None:
            handled = try_read_roman(tokens, i)

        if handled is None:
            handled = _try_colon_pair(tokens, i)

        if handled is None:
            handled = try_read_century_phrase(tokens, i)

        if handled is None and tok.kind == "number":
            handled = try_read_bucuk_fraction(tokens, i)

        if handled is None and tok.kind == "number":
            handled = try_read_colloquial_fraction(tokens, i)

        if handled is None and tok.kind == "number":
            handled = try_read_arithmetic(tokens, i)

        if handled is None and tok.kind == "number":
            handled = try_read_slash_idiom(tokens, i)

        if handled is None and (
            tok.kind == "number"
            and i + 2 < len(tokens)
            and tokens[i + 1].kind in ("symbol", "punct")
            and tokens[i + 1].text == "/"
            and tokens[i + 2].kind == "number"
        ):
            left = _spell_number_body(_split_number_token(tok.text)[0])
            right = _spell_number_body(
                _split_number_token(tokens[i + 2].text)[0]
            )
            handled = f"{left} bölü {right}", {i, i + 1, i + 2}

        if handled is None and tok.kind == "number":
            spoken = spell_number_token(tok, tokens, i, prepared)
            extra = range_extra_indices(tokens, i)
            use_skip = {i} | extra
            dot_idx = ordinal_dot_index(tokens, i, prepared)
            if dot_idx is not None:
                use_skip.add(dot_idx)
            handled = spoken, use_skip

        if handled is not None:
            parts.append(handled[0])
            skip |= handled[1]
            last = max(handled[1])
            pos = tokens[last].end
            i = last + 1
            continue

        # "Prof." ve "15." gibi okunmuş noktalar cümleyi bitirmez
        sentence_start = i == 0 or (tokens[i - 1].text in ".?!…" and i - 1 not in skip)
        abbrev = expand_abbrev_token(
            tokens,
            i,
            sentence_all_upper=all_upper,
            mixed_case=mixed,
            sentence_start=sentence_start,
        )
        if abbrev is not None:
            parts.append(abbrev[0])
            skip |= abbrev[1]
            last = max(abbrev[1])
            pos = tokens[last].end
            i = last + 1
            continue

        if tok.kind == "symbol" and tok.text == "&":
            parts.append("ve")
            pos = tok.end
            i += 1
            continue

        parts.append(tok.text)
        pos = tok.end
        i += 1

    parts.append(prepared[pos:])
    return "".join(parts)
