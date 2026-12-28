"""Para birimi ve ölçü; sayı yazıya dönmeden birlikte okunur."""

from __future__ import annotations

import csv
import re
from importlib.resources import files

from prengine.text.numbers import _attach_suffix, int_to_words, spell_digit_body
from prengine.text.tokens import Token, lower_tr

_UNITS: dict[str, tuple[str, str]] | None = None
_VOWELS_THIN = frozenset("eiöü")
_VOWELS_THICK = frozenset("aıou")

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
    m = re.match(r"^([₺$€%]?[\d.,]+[₺$€]?)(.*)$", text)
    if not m:
        return text, ""
    return m.group(1), m.group(2)


_CURRENCY_AFTER = frozenset({"₺", "$", "€"})


def _split_unit_word(text: str) -> tuple[str, str]:
    if "'" in text:
        head, _, tail = text.partition("'")
        return head, "'" + tail
    return text, ""


def _amount_words(body: str, *, decimal_as_virgul: bool = False) -> str:
    if body.startswith("%"):
        return spell_digit_body(body[1:])

    if "," in body:
        left, right = body.split(",", 1)
        if decimal_as_virgul and right.isdigit():
            return f"{spell_digit_body(left)} virgül {spell_digit_body(right)}"
        if right == "5" and len(right) == 1 and left and left != "0":
            return f"{spell_digit_body(left)} buçuk"
        return spell_digit_body(body)

    return spell_digit_body(body)


def _leading_currency_with_scale(
    body: str,
    core_body: str,
    tokens: list[Token],
    index: int,
    skip: set[int],
    unit: str,
) -> str | None:
    if not body[:1] in "₺$€":
        return None
    nxt0 = tokens[index + 1] if index + 1 < len(tokens) else None
    if nxt0 is None or nxt0.kind != "word" or nxt0.text not in _SCALE_WORDS:
        return None
    virgul = nxt0.text in frozenset({"milyar", "trilyon"})
    amt = _amount_words(core_body, decimal_as_virgul=virgul)
    skip.add(index + 1)
    return f"{amt} {nxt0.text} {unit}"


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
    suf = unit_tail[1:]
    if suf in ("ye", "ya"):
        return stem + _harmonize_dative(stem)
    if suf == "lik":
        return stem + _harmonize_lik(stem)
    return stem + suf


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

    core_body = body.lstrip("₺$€%").rstrip("₺$€")
    if body.startswith("₺") or body.endswith("₺"):
        scaled = _leading_currency_with_scale(
            body, core_body, tokens, index, skip, "lira"
        )
        if scaled is not None:
            return _money_out(scaled, num_tail), skip
        spoken = _lira_phrase(core_body)
        return _money_out(spoken, num_tail), skip

    if body.startswith("$") or body.endswith("$"):
        scaled = _leading_currency_with_scale(
            body, core_body, tokens, index, skip, "dolar"
        )
        if scaled is not None:
            return _money_out(scaled, num_tail), skip
        spoken = _dolar_euro_body(core_body, "dolar")
        return _money_out(spoken, num_tail), skip

    if body.startswith("€") or body.endswith("€"):
        scaled = _leading_currency_with_scale(
            body, core_body, tokens, index, skip, "euro"
        )
        if scaled is not None:
            return _money_out(scaled, num_tail), skip
        spoken = _dolar_euro_body(core_body, "euro")
        return _money_out(spoken, num_tail), skip

    if body.startswith("%") or body.endswith("%"):
        core = body.strip("%")
        spoken = f"yüzde {_amount_words(core)}"
        return _money_out(spoken, num_tail), skip

    if num_tail == "%":
        spoken = f"yüzde {_amount_words(core_body)}"
        return _money_out(spoken, ""), skip

    nxt = tokens[index + 1] if index + 1 < len(tokens) else None

    if nxt and nxt.kind == "word" and nxt.text in _SCALE_WORDS:
        scale = nxt.text
        nxt2 = tokens[index + 2] if index + 2 < len(tokens) else None
        if nxt2 and nxt2.kind == "word":
            head2, unit_tail = _split_unit_word(nxt2.text)
            if head2 == "TL":
                amt = f"{_amount_words(core_body)} {scale}"
                spoken = f"{amt} lira"
                skip.update({index + 1, index + 2})
                return _money_out(_apply_unit_suffix(spoken, unit_tail), num_tail), skip
        if nxt2 and nxt2.kind == "symbol" and nxt2.text == "$":
            amt = f"{_amount_words(core_body)} {scale}"
            spoken = f"{amt} dolar"
            skip.update({index + 1, index + 2})
            return _money_out(spoken, num_tail), skip
        if nxt2 and nxt2.kind == "symbol" and nxt2.text == "€":
            amt = f"{_amount_words(core_body)} {scale}"
            spoken = f"{amt} euro"
            skip.update({index + 1, index + 2})
            return _money_out(spoken, num_tail), skip

    if (
        nxt
        and nxt.kind == "symbol"
        and nxt.text in _CURRENCY_AFTER
        and nxt.text != "€"
    ):
        sym = nxt.text
        skip.add(index + 1)
        if sym == "₺":
            spoken = _lira_phrase(core_body)
        else:
            spoken = _dolar_euro_body(core_body, "dolar")
        return _money_out(spoken, num_tail), skip

    if nxt and nxt.kind == "symbol" and nxt.text == "%":
        skip.add(index + 1)
        spoken = f"yüzde {_amount_words(core_body)}"
        return _money_out(spoken, num_tail), skip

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
        return _money_out(spoken, num_tail), skip | extra

    if (
        nxt
        and nxt.kind == "word"
        and nxt.text in _SCALE_WORDS
    ):
        scale = nxt.text
        nxt2 = tokens[index + 2] if index + 2 < len(tokens) else None
        if nxt2 and nxt2.kind == "symbol" and nxt2.text == "$":
            spoken = f"{_amount_words(core_body)} {scale} dolar"
            skip.update({index + 1, index + 2})
            return _money_out(spoken, num_tail), skip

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