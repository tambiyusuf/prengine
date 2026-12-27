"""Para birimi ve ölçü; sayı yazıya dönmeden birlikte okunur."""

from __future__ import annotations

import csv
import re
from importlib.resources import files

from prengine.text.numbers import _attach_suffix, _decimal_read, int_to_words
from prengine.text.tokens import Token, lower_tr

_UNITS: dict[str, tuple[str, str]] | None = None
_VOWELS_THIN = frozenset("eiöü")
_VOWELS_THICK = frozenset("aıou")


def _load_units() -> dict[str, tuple[str, str]]:
    global _UNITS
    if _UNITS is not None:
        return _UNITS
    path = files("prengine.text").joinpath("data/units.tsv")
    out: dict[str, tuple[str, str]] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            key = row["unit"].strip()
            out[key] = (row["spoken"].strip(), row["harmony_stem"].strip())
    _UNITS = out
    return out


def _last_vowel(word: str) -> str:
    for ch in reversed(lower_tr(word)):
        if ch in _VOWELS_THIN | _VOWELS_THICK:
            return ch
    return "a"


def _harmonize_dative(stem: str) -> str:
    return "ye" if _last_vowel(stem) in _VOWELS_THIN else "ya"


def _harmonize_lik(stem: str) -> str:
    return "lik" if _last_vowel(stem) in _VOWELS_THIN else "lık"


def _split_number_token(text: str) -> tuple[str, str]:
    m = re.match(r"^([₺$€%]?[\d.,]+)(.*)$", text)
    if not m:
        return text, ""
    return m.group(1), m.group(2)


def _split_unit_word(text: str) -> tuple[str, str]:
    if "'" in text:
        head, _, tail = text.partition("'")
        return head, "'" + tail
    return text, ""


def _amount_words(body: str) -> str:
    if body.startswith("%"):
        inner = body[1:]
        if "," in inner:
            left, right = inner.split(",", 1)
            core = _decimal_read(left, right)
        else:
            core = int_to_words(int(inner))
        return core

    if "," in body:
        left, right = body.split(",", 1)
        if right == "5" and len(right) == 1 and left:
            return f"{int_to_words(int(left))} buçuk"
        return _decimal_read(left, right)

    return int_to_words(int(body))


def _lira_phrase(body: str) -> str:
    if "," in body:
        left, right = body.split(",", 1)
        if len(right) == 2 and right.isdigit():
            return (
                f"{int_to_words(int(left))} lira {int_to_words(int(right))} kuruş"
            )
        if right == "00":
            return f"{int_to_words(int(left))} lira"
        if right == "5" and len(right) == 1:
            return f"{int_to_words(int(left))} buçuk lira"
    return f"{int_to_words(int(body))} lira"


def _apply_unit_suffix(stem: str, unit_tail: str) -> str:
    if not unit_tail.startswith("'"):
        return stem + unit_tail
    suf = unit_tail[1:]
    if suf in ("ye", "ya"):
        return stem + _harmonize_dative(stem)
    if suf == "lik":
        return stem + _harmonize_lik(stem)
    return stem + suf


def _following_degree(tokens: list[Token], index: int) -> tuple[str, set[int]] | None:
    j = index + 1
    extra: set[int] = set()
    if j < len(tokens) and tokens[j].kind == "symbol" and tokens[j].text == "°":
        extra.add(j)
        j += 1
    if j < len(tokens) and tokens[j].kind == "word" and tokens[j].text[0] == "C":
        _, tail = _split_unit_word(tokens[j].text)
        extra.add(j)
        return tail, extra
    return None


def try_read_money_unit(
    tokens: list[Token],
    index: int,
    prepared: str,
    *,
    minus_index: int | None = None,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "number":
        return None

    body, num_tail = _split_number_token(tok.text)
    if not body or not any(ch.isdigit() for ch in body):
        return None

    skip: set[int] = {index}
    if minus_index is not None:
        skip.add(minus_index)

    # sıcaklık: -N °C
    if minus_index is not None:
        deg = _following_degree(tokens, index)
        if deg is not None:
            unit_tail, extra = deg
            skip |= extra
            amt = int_to_words(int(body))
            spoken = _attach_suffix(f"eksi {amt} derece santigrat", unit_tail)
            return spoken, skip

    core_body = body.lstrip("₺$€%")
    if body.startswith("₺"):
        spoken = _lira_phrase(core_body)
        return _attach_suffix(spoken, num_tail), skip

    if body.startswith("$"):
        spoken = f"{_amount_words(core_body)} dolar"
        return _attach_suffix(spoken, num_tail), skip

    if body.startswith("%"):
        spoken = f"yüzde {_amount_words(body)}"
        return _attach_suffix(spoken, num_tail), skip

    nxt = tokens[index + 1] if index + 1 < len(tokens) else None

    if nxt and nxt.kind == "symbol" and nxt.text == "€":
        extra: set[int] = {index + 1}
        unit_tail = ""
        j = index + 2
        if (
            j < len(tokens)
            and tokens[j].kind == "punct"
            and tokens[j].text == "'"
            and j + 1 < len(tokens)
            and tokens[j + 1].kind == "word"
        ):
            unit_tail = "'" + tokens[j + 1].text
            extra.update({j, j + 1})
        amt = _amount_words(core_body)
        spoken = _apply_unit_suffix(f"{amt} euro", unit_tail)
        return _attach_suffix(spoken, num_tail), skip | extra

    if nxt and nxt.kind == "word":
        head, unit_tail = _split_unit_word(nxt.text)
        if head.startswith("€") or head == "€":
            skip.add(index + 1)
            spoken = f"{_amount_words(core_body)} euro"
            return _attach_suffix(_apply_unit_suffix(spoken, unit_tail), num_tail), skip
        if head == "TL":
            skip.add(index + 1)
            spoken = _lira_phrase(core_body)
            return _attach_suffix(_apply_unit_suffix(spoken, unit_tail), num_tail), skip
        if head in ("km", "m", "cm", "kg", "g"):
            skip.add(index + 1)
            spoken, stem = _load_units()[head]
            amt = _amount_words(core_body)
            base = f"{amt} {spoken}"
            return _attach_suffix(_apply_unit_suffix(base, unit_tail), num_tail), skip

    deg = _following_degree(tokens, index)
    if deg is not None:
        unit_tail, extra = deg
        skip |= extra
        amt = _amount_words(core_body)
        spoken = f"{amt} derece santigrat"
        return _attach_suffix(spoken, unit_tail or num_tail), skip

    return None