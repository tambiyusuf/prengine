"""Tarih ve saat okunuşu; geçersiz biçimde parça parça sayı."""

from __future__ import annotations

import calendar
import csv
import re
from importlib.resources import files

from prengine.text.numbers import (
    _attach_suffix,
    _split_number_token,
    int_to_words,
)
from prengine.text.tokens import Token, lower_tr

_DATE_BODY = re.compile(r"^(\d{1,2})[./](\d{1,2})[./](\d{2,4})$")
_TIME_BODY = re.compile(r"^(\d{1,2}):(\d{2})$")
_TIME_DOT = re.compile(r"^(\d{1,2})\.(\d{2})$")
_RANGE_DASH = frozenset({"-", "\u2013", "\u2014"})

_MONTHS: dict[int, str] | None = None


def _months() -> dict[int, str]:
    global _MONTHS
    if _MONTHS is not None:
        return _MONTHS
    path = files("prengine.text").joinpath("data/months.tsv")
    out: dict[int, str] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            out[int(row["month"])] = row["name"].strip()
    _MONTHS = out
    return out


def _normalize_year(y: int) -> int:
    if y < 100:
        return 2000 + y if y < 50 else 1900 + y
    return y


def _valid_date(day: int, month: int, year: int) -> bool:
    if month < 1 or month > 12 or day < 1:
        return False
    year = _normalize_year(year)
    return day <= calendar.monthrange(year, month)[1]


def _spell_date_parts(body: str) -> str:
    parts = re.split(r"[./]", body)
    return " ".join(int_to_words(int(p)) for p in parts if p.isdigit())


def _spell_time_parts(body: str) -> str:
    left, right = body.split(":", 1)
    return f"{int_to_words(int(left))} {int_to_words(int(right))}"


def _valid_clock_time(hour: int, minute: int) -> bool:
    return 0 <= hour <= 23 and 0 <= minute <= 59


def _spoken_clock(hour: int, minute: int, minute_text: str) -> str:
    if minute == 0:
        return int_to_words(hour)
    if len(minute_text) == 2 and minute_text[0] == "0":
        min_spoken = " ".join(int_to_words(int(ch)) for ch in minute_text)
        return f"{int_to_words(hour)} {min_spoken}"
    return f"{int_to_words(hour)} {int_to_words(minute)}"


def _clock_body_spoken(body: str) -> str | None:
    m = _TIME_BODY.fullmatch(body)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
        if _valid_clock_time(hour, minute):
            return _spoken_clock(hour, minute, body.split(":", 1)[1])
        return _spell_time_parts(body)
    m = _TIME_DOT.fullmatch(body)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
        if _valid_clock_time(hour, minute):
            return _spoken_clock(hour, minute, m.group(2))
        return None
    return None


def try_read_saat_dot(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    if index < 1:
        return None
    prev = tokens[index - 1]
    if prev.kind != "word" or lower_tr(prev.text) != "saat":
        return None
    tok = tokens[index]
    if tok.kind != "number":
        return None
    body, tail = _split_number_token(tok.text)
    spoken = _clock_body_spoken(body)
    if spoken is None:
        return None
    return _attach_suffix(spoken, tail), {index}


def try_read_time_range(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "number":
        return None
    left_body, left_tail = _split_number_token(tok.text)
    if not _TIME_BODY.fullmatch(left_body):
        return None
    nxt = tokens[index + 1] if index + 1 < len(tokens) else None
    nxt2 = tokens[index + 2] if index + 2 < len(tokens) else None
    if nxt is None or nxt.kind != "punct" or nxt.text not in _RANGE_DASH:
        return None
    if nxt2 is None or nxt2.kind != "number":
        return None
    right_body, _ = _split_number_token(nxt2.text)
    if not _TIME_BODY.fullmatch(right_body):
        return None
    left = _clock_body_spoken(left_body)
    right = _clock_body_spoken(right_body)
    if left is None or right is None:
        return None
    spoken = _attach_suffix(f"{left} {right}", left_tail)
    return spoken, {index, index + 1, index + 2}


def try_read_date_time(body: str, tail: str) -> str | None:
    m = _DATE_BODY.fullmatch(body)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if _valid_date(d, mo, y):
            year = _normalize_year(y)
            spoken = f"{int_to_words(d)} {_months()[mo]} {int_to_words(year)}"
            return _attach_suffix(spoken, tail)
        return _attach_suffix(_spell_date_parts(body), tail)

    m = _TIME_BODY.fullmatch(body)
    if m:
        spoken = _clock_body_spoken(body)
        if spoken is not None:
            return _attach_suffix(spoken, tail)

    return None