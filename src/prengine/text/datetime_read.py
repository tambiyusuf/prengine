"""Tarih ve saat okunuşu; geçersiz biçimde parça parça sayı."""

from __future__ import annotations

import calendar
import csv
import re
from importlib.resources import files

from prengine.text.numbers import _attach_suffix, int_to_words

_DATE_BODY = re.compile(r"^(\d{1,2})[./](\d{1,2})[./](\d{2,4})$")
_TIME_BODY = re.compile(r"^(\d{1,2}):(\d{2})$")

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
        hour, minute = int(m.group(1)), int(m.group(2))
        min_text = body.split(":", 1)[1]
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            if minute == 0:
                spoken = int_to_words(hour)
            elif len(min_text) == 2 and min_text[0] == "0":
                min_spoken = " ".join(int_to_words(int(ch)) for ch in min_text)
                spoken = f"{int_to_words(hour)} {min_spoken}"
            else:
                spoken = f"{int_to_words(hour)} {int_to_words(minute)}"
            return _attach_suffix(spoken, tail)
        return _attach_suffix(_spell_time_parts(body), tail)

    return None