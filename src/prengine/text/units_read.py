"""Para birimi ve ölçü; sayı yazıya dönmeden birlikte okunur."""

from __future__ import annotations

import csv
import re
from importlib.resources import files

from prengine.text.case_suffix import attach_case, is_case_suffix
from prengine.text.numbers import _attach_suffix, int_to_words, spell_digit_body
from prengine.text.tokens import Token, lower_tr

_UNITS: dict[str, tuple[str, str]] | None = None
_SCALE_WORDS = frozenset({"bin", "milyon", "milyar", "trilyon"})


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


def _split_number_token(text: str) -> tuple[str, str]:
    m = re.match(r"^([₺$€%]?[\d.,]+[₺$€]?)(.*)$", text)
    if not m:
        return text, ""
    return m.group(1), m.group(2)


_CURRENCY = {"₺": "lira", "$": "dolar", "€": "euro", "TL": "lira"}


def _split_unit_word(text: str) -> tuple[str, str]:
    if "'" in text:
        head, _, tail = text.partition("'")
        return head, "'" + tail
    return text, ""


def _amount_words(body: str) -> str:
    if body.startswith("%"):
        return spell_digit_body(body[1:])

    if "," in body:
        left, right = body.split(",", 1)
        if right == "5" and len(right) == 1 and left and left != "0":
            return f"{spell_digit_body(left)} buçuk"
        return spell_digit_body(body)

    return spell_digit_body(body)


def _lira_phrase(body: str) -> str:
    if "," in body:
        left, right = body.split(",", 1)
        if len(right) == 2 and right.isdigit():
            return (
                f"{spell_digit_body(left)} lira {int_to_words(int(right))} kuruş"
            )
        if right == "00":
            return f"{spell_digit_body(left)} lira"
        if right == "5" and len(right) == 1:
            return f"{spell_digit_body(left)} buçuk lira"
    return f"{spell_digit_body(body)} lira"


def _apply_unit_suffix(stem: str, unit_tail: str) -> str:
    if not unit_tail.startswith("'"):
        return stem + unit_tail
    return attach_case(stem, unit_tail[1:])


def _money_out(spoken: str, num_tail: str) -> str:
    if num_tail.startswith("'"):
        return _apply_unit_suffix(spoken, num_tail)
    return _attach_suffix(spoken, num_tail)


def _sent_phrase(frac: str) -> str:
    return f"{int_to_words(int(frac))} sent"


def _dolar_euro_body(core_body: str, unit: str) -> str:
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d+", core_body):
        left, right = core_body.rsplit(",", 1)
        main = spell_digit_body(left.replace(".", ""))
        if len(right) == 2:
            return f"{main} {unit} {_sent_phrase(right)}"
        return f"{main} {unit} {spell_digit_body(right)}"
    if "," in core_body:
        left, right = core_body.split(",", 1)
        if len(right) == 2:
            return (
                f"{spell_digit_body(left)} {unit} {_sent_phrase(right)}"
            )
        if right == "5" and len(right) == 1 and left != "0":
            return f"{spell_digit_body(left)} buçuk {unit}"
    return f"{_amount_words(core_body)} {unit}"


def _scale_word(tok: Token | None) -> tuple[str, str] | None:
    """bin, bin'e, bine, milyonluk: büyüklük sözcüğü ve eki."""
    if tok is None or tok.kind != "word":
        return None
    head, tail = _split_unit_word(tok.text)
    if head in _SCALE_WORDS:
        return head, tail
    for scale in _SCALE_WORDS:
        rest = head[len(scale) :]
        if head.startswith(scale) and not tail and is_case_suffix(rest):
            return scale, "'" + rest
    return None


def _read_currency(
    tokens: list[Token], index: int, body: str, num_tail: str
) -> tuple[str, set[int]] | None:
    """₺40, 40 ₺, ₺40 bin'e, 40 bin TL'ye. Ek her zaman para biriminin sonuna gelir."""
    skip = {index}
    symbol = next((ch for ch in body if ch in _CURRENCY), "")
    amount = body.strip("₺$€")
    tail = num_tail
    j = index + 1
    scale = ""
    found = _scale_word(tokens[j]) if j < len(tokens) and not num_tail else None
    if found is not None and (symbol or not found[1]):
        scale, tail = found
        j += 1
    if not symbol and j < len(tokens) and not tail:
        tok = tokens[j]
        head, unit_tail = _split_unit_word(tok.text)
        if tok.kind in ("symbol", "word") and head in _CURRENCY:
            symbol, tail = head, unit_tail
            j += 1
            # 40 ₺'ye: kesme ve ek ayrı parçalardır
            if (
                tok.kind == "symbol"
                and j + 1 < len(tokens)
                and tokens[j].text == "'"
                and tokens[j + 1].kind == "word"
            ):
                tail = "'" + tokens[j + 1].text
                j += 2
    if not symbol:
        return None
    skip.update(range(index, j))
    unit = _CURRENCY[symbol]
    if scale:
        spoken = f"{_amount_words(amount)} {scale} {unit}"
    elif unit == "lira":
        spoken = _lira_phrase(amount)
    else:
        spoken = _dolar_euro_body(amount, unit)
    return _apply_unit_suffix(spoken, tail), skip


def _maybe_skip_unit_dot(
    tokens: list[Token],
    skip: set[int],
    after: int,
) -> None:
    dot_i = after + 1
    if dot_i >= len(tokens) or tokens[dot_i].kind != "punct":
        return
    if tokens[dot_i].text != ".":
        return
    nxt = tokens[dot_i + 1] if dot_i + 1 < len(tokens) else None
    if nxt is None or nxt.kind != "word":
        return
    ch = nxt.text[0]
    if ch.isalpha() and ch == lower_tr(ch):
        skip.add(dot_i)


def _following_degree(tokens: list[Token], index: int) -> tuple[str, set[int]] | None:
    j = index + 1
    extra: set[int] = set()
    if j >= len(tokens) or tokens[j].kind != "symbol" or tokens[j].text != "°":
        return None
    extra.add(j)
    j += 1
    if j >= len(tokens) or tokens[j].kind != "word":
        return None
    head, tail = _split_unit_word(tokens[j].text)
    if head != "C":
        return None
    extra.add(j)
    return tail, extra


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
            amt = spell_digit_body(body)
            spoken = _attach_suffix(f"eksi {amt} derece", unit_tail)
            return spoken, skip

    money = _read_currency(tokens, index, body, num_tail)
    if money is not None:
        spoken, used = money
        if minus_index is not None:
            spoken = "eksi " + spoken
        return spoken, skip | used

    core_body = body.strip("%")
    if body.startswith("%") or body.endswith("%"):
        core = body.strip("%")
        spoken = f"yüzde {_amount_words(core)}"
        return _attach_suffix(spoken, num_tail), skip

    if num_tail == "%":
        spoken = f"yüzde {_amount_words(core_body)}"
        return _money_out(spoken, ""), skip

    nxt = tokens[index + 1] if index + 1 < len(tokens) else None

    if nxt and nxt.kind == "symbol" and nxt.text == "%":
        skip.add(index + 1)
        spoken = f"yüzde {_amount_words(core_body)}"
        return _money_out(spoken, num_tail), skip

    if nxt and nxt.kind == "word":
        head, unit_tail = _split_unit_word(nxt.text)
        units = _load_units()
        if (
            head == "km"
            and index + 3 < len(tokens)
            and tokens[index + 2].kind == "symbol"
            and tokens[index + 2].text == "/"
            and tokens[index + 3].kind == "word"
        ):
            tail_unit = tokens[index + 3].text
            combo = f"km/{tail_unit}"
            if combo in units:
                spoken, _stem = units[combo]
                skip.update({index + 1, index + 2, index + 3})
                amt = _amount_words(core_body)
                base = f"{amt} {spoken}"
                return _attach_suffix(base, num_tail), skip
            if (
                tail_unit == "sa"
                and "km/sa" in units
            ):
                spoken, _stem = units["km/sa"]
                skip.update({index + 1, index + 2, index + 3})
                amt = _amount_words(core_body)
                base = f"{amt} {spoken}"
                return _attach_suffix(base, num_tail), skip
        unit_key = head
        if unit_key == "m" and index + 2 < len(tokens):
            n2 = tokens[index + 2]
            if n2.kind == "number" and n2.text in ("2", "3"):
                unit_key = f"m{n2.text}"
        if unit_key in units:
            skip.add(index + 1)
            if unit_key != head:
                skip.add(index + 2)
            spoken, _stem = units[unit_key]
            amt = _amount_words(core_body)
            base = f"{amt} {spoken}"
            unit_last = index + 1 if unit_key == head else index + 2
            _maybe_skip_unit_dot(tokens, skip, unit_last)
            return _money_out(_apply_unit_suffix(base, unit_tail), num_tail), skip

    deg = _following_degree(tokens, index)
    if deg is not None:
        unit_tail, extra = deg
        skip |= extra
        amt = _amount_words(core_body)
        spoken = f"{amt} derece"
        return _attach_suffix(spoken, unit_tail or num_tail), skip

    return None
