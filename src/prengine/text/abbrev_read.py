"""Kısaltma açılımı ve harf adları."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from importlib.resources import files

from prengine.text.case_suffix import attach_case
from prengine.text.morphology import _roots
from prengine.text.syllables import syllabify
from prengine.text.tokens import Token, lower_tr

_LETTER_DIGIT_RE = re.compile(r"^([A-ZÇĞİÖŞÜ]+)(\d+)$")

_EXPANSIONS: dict[str, str] | None = None
_EXPANSION_ROWS: list["_ExpansionRow"] | None = None
_READINGS: dict[str, str] | None = None
_PLACE_NAMES_LOWER: frozenset[str] | None = None

_ROMAN_CENTURY = re.compile(r"^[IVX]+$", re.IGNORECASE)
_POSITION_RANK = {"sonda": 0, "unvan": 1, "sayi": 2, "her": 3}


@dataclass(frozen=True)
class _ExpansionRow:
    literal: str
    expansion: str
    position: str

_LETTER_NAMES: dict[str, str] = {
    "b": "be",
    "c": "ce",
    "ç": "çe",
    "ğ": "ğe",
    "d": "de",
    "f": "fe",
    "g": "ge",
    "h": "he",
    "j": "je",
    "k": "ke",
    "l": "le",
    "m": "me",
    "n": "ne",
    "p": "pe",
    "r": "re",
    "s": "se",
    "ş": "şe",
    "t": "te",
    "v": "ve",
    "y": "ye",
    "z": "ze",
    "q": "kü",
    "w": "ve",
    "x": "iks",
}
_VOWEL_READINGS = {
    "A": "a",
    "E": "e",
    "I": "ı",
    "İ": "i",
    "O": "o",
    "Ö": "ö",
    "U": "u",
    "Ü": "ü",
}
_TR_CONSONANT_PAIRS = frozenset(
    {
        "lb",
        "lc",
        "lp",
        "lt",
        "rb",
        "rc",
        "rd",
        "rf",
        "rg",
        "rk",
        "rl",
        "rm",
        "rn",
        "rp",
        "rs",
        "rt",
        "rv",
        "rz",
        "mb",
        "mp",
        "nt",
        "nd",
        "nk",
        "ns",
        "st",
        "sp",
        "sk",
        "tr",
        "kr",
        "pr",
        "gr",
        "fr",
        "br",
        "dr",
        "kl",
        "pl",
        "bl",
        "çk",
        "şk",
        "lm",
        "nk",
    }
)
_VOWELS = frozenset("aeıioöuüAEIİOÖUÜ")
_VOWEL_STR = "aeıioöüAEIİOÖUÜ"


def _load_expansion_rows() -> list[_ExpansionRow]:
    global _EXPANSION_ROWS
    if _EXPANSION_ROWS is not None:
        return _EXPANSION_ROWS
    path = files("prengine.text").joinpath("data/abbrev_expansions.tsv")
    raw: list[_ExpansionRow] = []
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            raw.append(
                _ExpansionRow(
                    literal=row["abbrev"].strip(),
                    expansion=row["expansion"].strip(),
                    position=(row.get("position") or "her").strip() or "her",
                )
            )
    grouped: dict[str, list[_ExpansionRow]] = {}
    for item in raw:
        grouped.setdefault(item.literal, []).append(item)
    out: list[_ExpansionRow] = []
    for literal, items in grouped.items():
        items.sort(key=lambda r: _POSITION_RANK.get(r.position, 9))
        out.extend(items)
    out.sort(key=lambda r: len(r.literal), reverse=True)
    _EXPANSION_ROWS = out
    return _EXPANSION_ROWS


def _load_expansions() -> dict[str, str]:
    global _EXPANSIONS
    if _EXPANSIONS is not None:
        return _EXPANSIONS
    out: dict[str, str] = {}
    for row in _load_expansion_rows():
        out.setdefault(row.literal, row.expansion)
    _EXPANSIONS = out
    return _EXPANSIONS


def _word_starts_upper(word: str) -> bool:
    for ch in word:
        if ch.isalpha():
            return _is_upper_letter(ch)
    return False


def _prev_word(tokens: list[Token], index: int) -> str | None:
    j = index - 1
    while j >= 0:
        if tokens[j].kind == "word":
            return tokens[j].text
        if tokens[j].kind == "punct":
            j -= 1
            continue
        return None
    return None


def _next_word(tokens: list[Token], after_index: int) -> str | None:
    j = after_index + 1
    while j < len(tokens):
        if tokens[j].kind == "word":
            return tokens[j].text
        if tokens[j].kind == "punct" and tokens[j].text == ".":
            j += 1
            continue
        j += 1
    return None


def _prev_is_number(tokens: list[Token], index: int) -> bool:
    j = index - 1
    while j >= 0 and tokens[j].kind == "punct" and tokens[j].text in ".,":
        j -= 1
    return j >= 0 and tokens[j].kind == "number"


def _expansion_applies(row: _ExpansionRow, tokens: list[Token], index: int) -> bool:
    if row.position == "her":
        return True
    if row.position == "sayi":
        return _prev_is_number(tokens, index)
    if row.position == "unvan":
        nxt = _next_word(tokens, index)
        return nxt is not None and _word_starts_upper(nxt)
    if row.position == "sonda":
        prev = _prev_word(tokens, index)
        return prev is not None and _word_starts_upper(prev)
    return False


def _join_suffix(spoken: str, tail: str) -> str:
    """Eki son harfin adına bitiştirir: TBMM'nin → te be me menin, PDF'i → pe de feyi."""
    return attach_case(spoken, lower_tr(tail)) if tail else spoken


def _capital(row: _ExpansionRow) -> str:
    """Cümle başındaki açılım büyük harfle başlar: Dr. → Doktor."""
    first = row.expansion.split()[0]
    if not _is_upper_letter(row.literal[0]) or first in _LETTER_NAMES.values():
        return row.expansion
    return {"i": "İ", "ı": "I"}.get(first[0], first[0].upper()) + row.expansion[1:]


def _reading_with_suffix(word: str) -> str | None:
    readings = _load_readings()
    if "'" in word:
        head, _, tail = word.partition("'")
        if head not in readings:
            return None
        spoken = readings[head]
        if spoken == head:
            return word
        if " " in spoken:
            return _join_suffix(spoken, tail)
        return spoken + tail
    if word in readings:
        return readings[word]
    return None


def _roman_century_value(word: str) -> int | None:
    if not _ROMAN_CENTURY.fullmatch(word):
        return None
    s = word.upper()
    n = 0
    prev = 0
    for ch in reversed(s):
        val = {"I": 1, "V": 5, "X": 10}.get(ch, 0)
        if val < prev:
            n -= val
        else:
            n += val
        prev = val
    return n if n > 0 else None


def try_read_century_phrase(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    from prengine.text.numbers import _split_number_token, ordinal_to_words

    n: int | None = None
    if tok.kind == "number":
        body, tail = _split_number_token(tok.text)
        if tail or not body.isdigit():
            return None
        n = int(body)
    elif tok.kind == "word":
        n = _roman_century_value(tok.text)
        if n is None:
            return None
    else:
        return None

    if index + 3 >= len(tokens):
        return None
    if tokens[index + 1].kind != "punct" or tokens[index + 1].text != ".":
        return None
    yy = tokens[index + 2]
    yy_dot = tokens[index + 3]
    if yy.kind != "word" or lower_tr(yy.text) != "yy":
        return None
    if yy_dot.kind != "punct" or yy_dot.text != ".":
        return None
    spoken = f"{ordinal_to_words(n)} yüzyıl"
    return spoken, {index, index + 1, index + 2, index + 3}


def _try_abbrev_expansion(
    tokens: list[Token],
    index: int,
    *,
    min_dots: int = 0,
    sentence_start: bool = False,
) -> tuple[str, set[int]] | None:
    for row in _load_expansion_rows():
        dot_count = row.literal.count(".")
        if dot_count < min_dots:
            continue
        if min_dots == 0 and dot_count >= 2:
            continue
        if min_dots >= 2 and dot_count < 2:
            continue
        ok, used = _match_abbrev_literal(tokens, index, row.literal)
        if not ok:
            continue
        if _expansion_applies(row, tokens, index):
            return (_capital(row) if sentence_start else row.expansion), used
    return None


def _load_place_names_lower() -> frozenset[str]:
    global _PLACE_NAMES_LOWER
    if _PLACE_NAMES_LOWER is not None:
        return _PLACE_NAMES_LOWER
    path = files("prengine.text").joinpath("data/places.tsv")
    out: set[str] = set()
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            out.add(lower_tr(row["name"].strip()))
    _PLACE_NAMES_LOWER = frozenset(out)
    return _PLACE_NAMES_LOWER


def _has_vowel(word: str) -> bool:
    return any(ch in _VOWELS for ch in word if ch.isalpha())


def _preserve_as_word(word: str) -> bool:
    if not _word_all_upper(word):
        return False
    lw = lower_tr(word)
    if lw in _load_place_names_lower():
        return True
    alpha = [ch for ch in word if ch.isalpha()]
    return len(alpha) >= 6 and _has_vowel(word)


def _load_readings() -> dict[str, str]:
    global _READINGS
    if _READINGS is not None:
        return _READINGS
    path = files("prengine.text").joinpath("data/abbrev_readings.tsv")
    out: dict[str, str] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            out[row["abbrev"].strip()] = row["reading"].strip()
    _READINGS = out
    return _READINGS


def _is_upper_letter(ch: str) -> bool:
    lw = lower_tr(ch)
    return ch != lw and ch.isalpha()


def _word_all_upper(word: str) -> bool:
    letters = [ch for ch in word if ch.isalpha()]
    if not letters:
        return False
    return all(_is_upper_letter(ch) for ch in letters)


def _sentence_all_upper(tokens: list[Token]) -> bool:
    words = [t.text for t in tokens if t.kind == "word"]
    if len(words) < 2:
        return False
    return all(_word_all_upper(w) for w in words)


def _mixed_case_text(tokens: list[Token]) -> bool:
    words = [t.text for t in tokens if t.kind == "word"]
    if len(words) < 2:
        return False
    has_upper = any(_word_all_upper(w) for w in words)
    has_lower = any(
        any(ch.isalpha() and not _is_upper_letter(ch) for ch in w) for w in words
    )
    return has_upper and has_lower


def _word_like_acronym(word: str) -> bool:
    if len(word) < 3 or not _word_all_upper(word):
        return False
    lw = lower_tr(word)
    if lw.endswith("kara") and len(lw) >= 6:
        return False
    if lw.endswith("parta") and len(lw) >= 6:
        return False
    syls = syllabify(lw)
    for syl in syls:
        if not any(c in _VOWELS for c in syl):
            return False
        onset = "".join(c for c in syl if c not in _VOWELS)
        if len(onset) > 2:
            return False
        if len(onset) == 2 and onset not in _TR_CONSONANT_PAIRS:
            return False
    if len(lw) >= 2:
        pair = lw[-2:]
        if (
            pair[0] not in _VOWELS
            and pair[1] not in _VOWELS
            and pair not in _TR_CONSONANT_PAIRS
        ):
            return False
    return True


def _letter_by_letter(word: str) -> str:
    parts: list[str] = []
    for ch in word:
        if ch in _VOWEL_READINGS:
            parts.append(_VOWEL_READINGS[ch])
            continue
        key = lower_tr(ch)
        if key in _LETTER_NAMES:
            parts.append(_LETTER_NAMES[key])
            continue
        parts.append(ch)
    return " ".join(parts)


def _vowelless(word: str) -> bool:
    letters = [ch for ch in word if ch.isalpha()]
    return bool(letters) and not any(ch in _VOWELS for ch in letters)


def _emphasized_root_word(word: str) -> bool:
    if not _word_all_upper(word):
        return False
    return lower_tr(word) in _roots()


def _upper_letters_spoken(
    word: str,
    *,
    sentence_all_upper: bool,
    mixed_case: bool,
    has_following_dot: bool,
) -> str | None:
    readings = _load_readings()
    if word in readings:
        return readings[word]
    if _emphasized_root_word(word):
        return None
    if _preserve_as_word(word):
        return None
    if sentence_all_upper:
        return None
    if len(word) >= 3 and _word_like_acronym(word):
        return word
    if _vowelless(word) and len(word) >= 2:
        return _letter_by_letter(word)
    if 2 <= len(word) <= 4 and _word_all_upper(word):
        return _letter_by_letter(word)
    return None


def expand_abbrev_word(
    word: str,
    *,
    sentence_all_upper: bool,
    has_following_dot: bool,
    mixed_case: bool = False,
) -> str | None:
    if len(word) == 1 and _is_upper_letter(word):
        return None

    if has_following_dot and re.fullmatch(r"[IVX]+", word, re.IGNORECASE):
        return None

    if "'" in word:
        reading_out = _reading_with_suffix(word)
        if reading_out is not None:
            return reading_out
        head, _, tail = word.partition("'")
        if _preserve_as_word(head):
            return None
        if (
            _word_all_upper(head)
            and len(head) >= 3
            and _word_like_acronym(head)
        ):
            return word
        inner = expand_abbrev_word(
            head,
            sentence_all_upper=sentence_all_upper,
            has_following_dot=False,
            mixed_case=mixed_case,
        )
        if inner is None and _word_all_upper(head) and len(head) >= 2:
            if _vowelless(head) or not (
                len(head) >= 3 and _word_like_acronym(head)
            ):
                inner = _letter_by_letter(head)
        if inner is None:
            return None
        if _word_all_upper(head) and inner == _letter_by_letter(head):
            return _join_suffix(inner, tail)
        return inner + tail

    reading_out = _reading_with_suffix(word)
    if reading_out is not None:
        return reading_out

    if not _word_all_upper(word) or len(word) < 2:
        return None

    if _preserve_as_word(word):
        return None

    if sentence_all_upper:
        return None

    if mixed_case:
        spoken = _upper_letters_spoken(
            word,
            sentence_all_upper=False,
            mixed_case=True,
            has_following_dot=has_following_dot,
        )
        if spoken is not None:
            return spoken
        return None

    if has_following_dot and re.fullmatch(r"[IVX]+", word, re.IGNORECASE):
        return None

    if _vowelless(word):
        return _letter_by_letter(word)

    if len(word) >= 3 and _word_like_acronym(word):
        return word

    if not _word_all_upper(word):
        return None

    if 2 <= len(word) <= 4:
        return _letter_by_letter(word)
    return None


def expand_letter_digit_word(
    word: str,
    *,
    sentence_all_upper: bool,
    mixed_case: bool,
) -> str | None:
    m = _LETTER_DIGIT_RE.fullmatch(word)
    if not m:
        return None
    letters, digits = m.group(1), m.group(2)
    from prengine.text.numbers import spell_digit_body

    head = expand_abbrev_word(
        letters,
        sentence_all_upper=sentence_all_upper,
        has_following_dot=False,
        mixed_case=mixed_case,
    )
    if head is None:
        if len(letters) == 1 and _is_upper_letter(letters):
            head = _VOWEL_READINGS.get(letters) or _letter_by_letter(letters)
        else:
            head = _upper_letters_spoken(
                letters,
                sentence_all_upper=sentence_all_upper,
                mixed_case=mixed_case,
                has_following_dot=False,
            )
    if head is None:
        return None
    return f"{head} {spell_digit_body(digits)}"


def _match_abbrev_literal(
    tokens: list[Token],
    index: int,
    literal: str,
) -> tuple[bool, set[int]]:
    pos = index
    i = 0
    used: set[int] = set()
    while i < len(literal):
        if literal[i].isspace():
            i += 1
            continue
        if literal[i] == ".":
            if (
                pos >= len(tokens)
                or tokens[pos].kind != "punct"
                or tokens[pos].text != "."
            ):
                return False, set()
            used.add(pos)
            pos += 1
            i += 1
            continue
        j = i
        while j < len(literal) and literal[j] not in ".:":
            j += 1
        part = literal[i:j]
        if (
            pos >= len(tokens)
            or tokens[pos].kind != "word"
            or tokens[pos].text != part
        ):
            return False, set()
        used.add(pos)
        pos += 1
        i = j
    if i < len(literal):
        if literal[i] == ":":
            if (
                pos >= len(tokens)
                or tokens[pos].kind != "punct"
                or tokens[pos].text != ":"
            ):
                return False, set()
            used.add(pos)
        return True, used
    return True, used


def _try_multi_dot_abbrev(
    tokens: list[Token],
    index: int,
    *,
    sentence_start: bool = False,
) -> tuple[str, set[int]] | None:
    return _try_abbrev_expansion(
        tokens, index, min_dots=2, sentence_start=sentence_start
    )


def try_read_word_hyphen_number(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "word" or "'" in tok.text:
        return None
    dash = tokens[index + 1] if index + 1 < len(tokens) else None
    num = tokens[index + 2] if index + 2 < len(tokens) else None
    if dash is None or dash.kind != "punct" or dash.text != "-":
        return None
    if num is None or num.kind != "number":
        return None
    if tok.end != dash.start or dash.end != num.start:
        return None
    from prengine.text.numbers import _split_number_token, spell_digit_body

    body, _ = _split_number_token(num.text)
    spoken = f"{tok.text} {spell_digit_body(body)}"
    return spoken, {index, index + 1, index + 2}


def try_read_digit_letter_suffix(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "number":
        return None
    nxt = tokens[index + 1] if index + 1 < len(tokens) else None
    if nxt is None or nxt.kind != "word" or len(nxt.text) != 1:
        return None
    if not _is_upper_letter(nxt.text):
        return None
    if tok.end != nxt.start:
        return None
    from prengine.text.numbers import _split_number_token, spell_digit_body

    body, tail = _split_number_token(tok.text)
    if tail:
        return None
    head = _letter_by_letter(nxt.text)
    spoken = f"{spell_digit_body(body)} {head}"
    return spoken, {index, index + 1}


def try_read_letter_hyphen_number(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "word" or len(tok.text) != 1 or not _is_upper_letter(tok.text):
        return None
    dash = tokens[index + 1] if index + 1 < len(tokens) else None
    num = tokens[index + 2] if index + 2 < len(tokens) else None
    if dash is None or dash.kind != "punct" or dash.text != "-":
        return None
    if num is None or num.kind != "number":
        return None
    from prengine.text.numbers import _split_number_token, spell_digit_body

    body, _ = _split_number_token(num.text)
    head = _VOWEL_READINGS.get(tok.text, _letter_by_letter(tok.text))
    spoken = f"{head} {spell_digit_body(body)}"
    return spoken, {index, index + 1, index + 2}


def expand_abbrev_token(
    tokens: list[Token],
    index: int,
    *,
    sentence_all_upper: bool,
    mixed_case: bool,
    sentence_start: bool = False,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "word":
        return None

    multi = _try_multi_dot_abbrev(tokens, index, sentence_start=sentence_start)
    if multi is not None:
        return multi

    reading = _reading_with_suffix(tok.text)
    if reading is not None:
        return reading, {index}

    nxt = tokens[index + 1] if index + 1 < len(tokens) else None
    nxt2 = tokens[index + 2] if index + 2 < len(tokens) else None

    if nxt is not None and nxt.kind == "punct" and nxt.text == ":":
        expansions = _load_expansions()
        key = f"{tok.text}:"
        if key in expansions:
            if key in ("Tel:", "No:") and (
                nxt2 is None or nxt2.kind != "number"
            ):
                return None
            return expansions[key], {index, index + 1}

    has_dot = nxt is not None and nxt.kind == "punct" and nxt.text == "."

    if has_dot:
        expanded = _try_abbrev_expansion(
            tokens, index, min_dots=0, sentence_start=sentence_start
        )
        if expanded is not None:
            return expanded

    digit_word = expand_letter_digit_word(
        tok.text,
        sentence_all_upper=sentence_all_upper,
        mixed_case=mixed_case,
    )
    if digit_word is not None:
        return digit_word, {index}

    out = expand_abbrev_word(
        tok.text,
        sentence_all_upper=sentence_all_upper,
        has_following_dot=has_dot,
        mixed_case=mixed_case,
    )
    if out is None:
        return None
    skip = {index}
    if has_dot:
        key = f"{tok.text}."
        if any(r.literal == key for r in _load_expansion_rows()):
            skip.add(index + 1)
    return out, skip