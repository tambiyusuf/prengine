"""E-posta ve web adreslerini söylendiği gibi yazar."""

from __future__ import annotations

import re

from prengine.text.abbrev_read import _join_suffix, _letter_by_letter
from prengine.text.numbers import spell_digit_body

# şemasız adreste yalnız bunlar aranır, "geldi.Sonra" adres sayılmasın
_TLDS = "com|net|org|edu|gov|info|biz|tr|io|ai|app|dev|tv"
_LABEL = r"[A-Za-z0-9çğıöşüÇĞİÖŞÜ](?:[A-Za-z0-9çğıöşüÇĞİÖŞÜ-]*[A-Za-z0-9çğıöşüÇĞİÖŞÜ])?"
_TAIL = r"(?:'(?P<ek>[a-zçğıöşü]+))?"
_PATH = r"(?P<yol>/[^\s?#'\"()<>]*)?(?P<sorgu>[?#][^\s'\"()<>]*)?"

_EMAIL = re.compile(
    rf"(?<![\w@.])(?P<ad>[\w.+-]*\w)@(?P<alan>{_LABEL}(?:\.{_LABEL})+){_TAIL}"
)
_URL = re.compile(
    rf"(?<![\w@./])(?:https?://(?P<a1>{_LABEL}(?:\.{_LABEL})+)"
    rf"|(?P<a2>www\.{_LABEL}(?:\.{_LABEL})+)"
    rf"|(?P<a3>{_LABEL}(?:\.{_LABEL})*\.(?:{_TLDS}))(?![\w@-]|\.\w))"
    rf"{_PATH}{_TAIL}",
)

_READ = {"com": "kom", "www": "ve ve ve", "https": "", "http": ""}
_SYMBOLS = {
    ".": "nokta",
    "-": "tire",
    "_": "alt çizgi",
    "/": "bölü",
    "+": "artı",
    "@": "et",
    "=": "eşittir",
    "&": "ve",
    "%": "yüzde",
    "~": "tilde",
}
_VOWELS = frozenset("aeıioöuüAEIİOÖUÜ")


def _read_word(word: str) -> str:
    low = word.lower()
    if low in _READ:
        return _READ[low]
    if len(word) <= 2 or not any(ch in _VOWELS for ch in word):
        return _letter_by_letter(word.replace("i", "İ").upper())
    return word


def _read_parts(text: str) -> str:
    out: list[str] = []
    for part in re.findall(r"\d+|[^\W\d_]+|.", text):
        if part.isdigit():
            out.append(spell_digit_body(part))
        elif part.isalpha():
            out.append(_read_word(part))
        elif part in _SYMBOLS:
            out.append(_SYMBOLS[part])
    return " ".join(p for p in out if p)


def _with_suffix(spoken: str, suffix: str | None) -> str:
    if not suffix:
        return spoken
    # harf harf biten adreste ek son harfe bitişir: te reye
    last = spoken.rsplit(" ", 1)[-1]
    return _join_suffix(spoken, suffix) if len(last) <= 2 else f"{spoken}'{suffix}"


def _email(m: re.Match[str]) -> str:
    return _with_suffix(_read_parts(f"{m['ad']}@{m['alan']}"), m["ek"])


def _url(m: re.Match[str]) -> str:
    path = m["yol"] or ""
    # cümle sonundaki noktalama adresin parçası değildir
    end = ""
    if path and not m["sorgu"]:
        kept = path.rstrip(".,!:;")
        path, end = kept, path[len(kept) :]
    elif m["sorgu"] and m["sorgu"][-1] in ".,!?:;":
        end = m["sorgu"][-1]
    host = m["a1"] or m["a2"] or m["a3"]
    # ? ve # sonrası okunmaz
    return _with_suffix(_read_parts(host + path.rstrip("/")), m["ek"]) + end


def read_web(text: str) -> str:
    if "@" not in text and "." not in text:
        return text
    return _URL.sub(_url, _EMAIL.sub(_email, text))
