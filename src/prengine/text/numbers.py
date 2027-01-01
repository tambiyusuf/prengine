"""Rakam ve sayı parçalarını okunuş yazısına çevirir."""

from __future__ import annotations

import csv
import re
from importlib.resources import files

from prengine.text.morphology import analyze
from prengine.text.tokens import Token, lower_tr

_SLASH_IDIOMS: dict[tuple[str, str], str] | None = None

_ONES = (
    "sıfır",
    "bir",
    "iki",
    "üç",
    "dört",
    "beş",
    "altı",
    "yedi",
    "sekiz",
    "dokuz",
)
_TENS = (
    "",
    "on",
    "yirmi",
    "otuz",
    "kırk",
    "elli",
    "altmış",
    "yetmiş",
    "seksen",
    "doksan",
)
_SCALES = (
    (1_000_000_000_000, "trilyon"),
    (1_000_000_000, "milyar"),
    (1_000_000, "milyon"),
    (1_000, "bin"),
    (100, "yüz"),
)

_ORD_ONES = (
    "sıfırıncı",
    "birinci",
    "ikinci",
    "üçüncü",
    "dördüncü",
    "beşinci",
    "altıncı",
    "yedinci",
    "sekizinci",
    "dokuzuncu",
)
_ORD_TENS_PREFIX = _TENS
_ORD_TENS_SPECIAL = {
    "on": "onuncu",
    "yirmi": "yirminci",
    "otuz": "otuzuncu",
    "kırk": "kırkıncı",
    "elli": "ellinci",
    "altmış": "altmışıncı",
    "yetmiş": "yetmişinci",
    "seksen": "sekseninci",
    "doksan": "doksanıncı",
}


def _join_parts(parts: list[str]) -> str:
    return " ".join(p for p in parts if p)


def int_to_words(n: int) -> str:
    if n < 0:
        return "eksi " + int_to_words(-n)
    if n < 10:
        return _ONES[n]
    if n < 100:
        on, bir = divmod(n, 10)
        if bir == 0:
            return _TENS[on]
        return f"{_TENS[on]} {_ONES[bir]}".strip()
    if n < 1000:
        yuz, rem = divmod(n, 100)
        head = "yüz" if yuz == 1 else f"{_ONES[yuz]} yüz"
        if rem == 0:
            return head
        return f"{head} {int_to_words(rem)}"
    parts: list[str] = []
    rest = n
    for scale, name in _SCALES:
        if rest < scale:
            continue
        count, rest = divmod(rest, scale)
        if scale == 1000:
            if count == 1:
                parts.append("bin")
            else:
                parts.append(f"{int_to_words(count)} bin")
        elif scale == 100:
            if count == 1:
                parts.append("yüz")
            else:
                parts.append(f"{int_to_words(count)} yüz")
        else:
            parts.append(f"{int_to_words(count)} {name}")
    if rest:
        parts.append(int_to_words(rest))
    return _join_parts(parts)


def _digit_sequence(s: str) -> str:
    return " ".join(_ONES[int(ch)] for ch in s if ch.isdigit())


def _parse_thousands_dots(body: str) -> int:
    return int(body.replace(".", ""))


def _thousands_dot_pattern(body: str) -> bool:
    return bool(re.fullmatch(r"\d{1,3}(?:\.\d{3})+", body))


def _spell_times_notation(body: str) -> str | None:
    if "x" not in body.lower():
        return None
    parts = re.split(r"[xX]", body)
    if len(parts) < 2 or not all(p.isdigit() for p in parts):
        return None
    return " çarpı ".join(spell_digit_body(p) for p in parts)


def spell_digit_body(body: str) -> str:
    """Sayı gövdesini okunuş yazar; tanınmaz biçimde rakamları tek tek okur."""
    if not body:
        return "sıfır"
    times = _spell_times_notation(body)
    if times is not None:
        return times
    body = body.lstrip("₺$€%").rstrip("₺$€")
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d+", body):
        left, right = body.rsplit(",", 1)
        return _decimal_read(left.replace(".", ""), right)
    if _thousands_dot_pattern(body):
        return int_to_words(_parse_thousands_dots(body))
    if "," in body:
        left, right = body.split(",", 1)
        return _decimal_read(left, right)
    if body.isdigit():
        if len(body) >= 10 or (body.startswith("0") and len(body) > 1):
            return _digit_sequence(body)
        return int_to_words(int(body))
    if "." in body:
        parts = [p for p in body.split(".") if p]
        if parts and all(p.isdigit() for p in parts):
            if all(len(p) == 3 for p in parts[1:]):
                return int_to_words(int("".join(parts)))
            if len(parts) == 2 and len(parts[1]) == 1:
                return _decimal_read(parts[0], parts[1])
            if len(parts) == 2 and len(parts[1]) <= 2:
                return _decimal_read(parts[0], parts[1])
    digits = "".join(ch for ch in body if ch.isdigit())
    if not digits:
        return body
    if len(digits) >= 10 or (digits.startswith("0") and len(digits) > 1):
        return _digit_sequence(digits)
    return int_to_words(int(digits))


def _decimal_read(int_part: str, frac: str) -> str:
    left = int_to_words(int(int_part)) if int_part else "sıfır"
    if frac == "5" and len(frac) == 1 and int_part != "0":
        return f"{left} buçuk"
    if int_part == "0" and frac == "5":
        return f"{left} virgül beş"
    if frac.startswith("0"):
        right = " ".join(_ONES[int(ch)] for ch in frac)
        return f"{left} virgül {right}"
    if len(frac) <= 2:
        return f"{left} virgül {int_to_words(int(frac))}"
    right = " ".join(_ONES[int(ch)] for ch in frac)
    return f"{left} virgül {right}"


def ordinal_to_words(n: int) -> str:
    if n < 10:
        return _ORD_ONES[n]
    if n < 100:
        on, bir = divmod(n, 10)
        if bir == 0:
            return _ORD_TENS_SPECIAL[_TENS[on]]
        tens = _ORD_TENS_PREFIX[on]
        return f"{tens} {_ORD_ONES[bir]}".strip()
    cardinal = int_to_words(n)
    for old, new in (
        ("bir", "birinci"),
        ("iki", "ikinci"),
        ("üç", "üçüncü"),
        ("dört", "dördüncü"),
        ("beş", "beşinci"),
        ("yedi", "yedinci"),
        ("on", "onuncu"),
    ):
        if cardinal.endswith(old):
            return cardinal[: -len(old)] + new
    return cardinal + "ıncı"


def _split_number_token(text: str) -> tuple[str, str]:
    m = re.match(
        r"^([₺$€%]?[\d.,/:-]*\d[\d.,/:-]*)([₺$€]?)(.*)$",
        text,
    )
    if not m:
        return text, ""
    return m.group(1) + m.group(2), m.group(3)


def _spell_core(body: str) -> str:
    if "/" in body and not body.startswith("/"):
        a, b = body.split("/", 1)
        return f"{spell_digit_body(a)} bölü {spell_digit_body(b)}"

    if body.startswith("%"):
        return f"yüzde {spell_digit_body(body[1:])}"

    return spell_digit_body(body)


def _spell_number_body(body: str) -> str:
    return _spell_core(body)


def _ulestirme(body: str, tail: str) -> str | None:
    if not tail.startswith(("'", "’")):
        return None
    suf = tail[1:]
    if suf != "er" or not body.isdigit():
        return None
    if len(body) > 1:
        cardinal = int_to_words(int(body))
        if cardinal.endswith("yüz"):
            return cardinal[:-3] + "yüzer"
        return cardinal + "er"
    n = int(body)
    stem = _ONES[n]
    if stem == "üç":
        return "üçer"
    if stem == "dört":
        return "dörder"
    if stem == "altı":
        return "altışar"
    return stem + "er"


def _ordinal_suffix(tail: str) -> bool:
    if not tail.startswith(("'", "’")):
        return False
    suf = lower_tr(tail[1:])
    return bool(re.fullmatch(r"nc[ıiuü]|inci|ıncı|uncu|üncü", suf))


def _ordinal_context(tokens: list[Token], index: int, prepared: str) -> bool:
    nxt = tokens[index + 1] if index + 1 < len(tokens) else None
    if nxt is None or nxt.kind != "punct" or nxt.text != ".":
        return False
    after = nxt.end
    if after >= len(prepared):
        return False
    pos = after
    while pos < len(prepared) and prepared[pos].isspace():
        pos += 1
    if pos >= len(prepared):
        return False
    nxt2 = tokens[index + 2] if index + 2 < len(tokens) else None
    if nxt2 is None or nxt2.kind != "word":
        return False
    if lower_tr(nxt2.text) == "yy":
        return False
    ch = nxt2.text[0]
    return ch == lower_tr(ch) or _ordinal_name(tokens, index)


# adı sıra sayısıyla kurulan yerler, birimler ve dönemler
_NUMBERED = frozenset(
    "cadde sokak bölüm kısım cilt madde yüzyıl dönem sezon hafta etap tur lig sınıf kat "
    "ordu kolordu tümen daire noter bölge asliye abdülhamid abdülhamit bayezid beyazıt".split()
)
# "Sayı 2." ve "Yaşı 25." cümleyi bitirir, sonraki büyük harf yeni cümlenindir
_TAKES_NUMBER = frozenset(
    "sayı no numara yaş yıl sıra puan not skor sonuç toplam oran bölüm madde sayfa kat "
    "saat bilet adet miktar fiyat boy kilo derece tane nüfus cevap yanıt soru".split()
)


def _root(word: str) -> str:
    stem = lower_tr(word).split("'")[0]
    if stem in _NUMBERED or stem in _TAKES_NUMBER:
        return stem
    parsed = analyze(stem)
    return parsed.root if parsed else stem


def _ordinal_name(tokens: list[Token], index: int) -> bool:
    """Büyük harfli addan önceki sayı sıra mı, yoksa cümlenin sonu mu?"""
    before = index - 1
    if before >= 0 and tokens[before].text == ":":
        before -= 1
    if before >= 0 and _root(tokens[before].text) in _TAKES_NUMBER:
        return False
    if len(tokens[index].text) > 4:
        return False
    name = _root(tokens[index + 2].text)
    if name == "dünya":
        # tek başına "Dünya" yeni cümlenin öznesi olabilir
        after = tokens[index + 3] if index + 3 < len(tokens) else None
        return after is not None and _root(after.text) == "savaş"
    return name in _NUMBERED


_RANGE_DASH = frozenset({"-", "\u2013", "\u2014"})


def _range_spelled(tokens: list[Token], index: int, left_body: str) -> str | None:
    nxt = tokens[index + 1] if index + 1 < len(tokens) else None
    if nxt is None or nxt.kind != "punct" or nxt.text not in _RANGE_DASH:
        return None
    nxt2 = tokens[index + 2] if index + 2 < len(tokens) else None
    if nxt2 is None or nxt2.kind != "number":
        return None
    right_body, _right_tail = _split_number_token(nxt2.text)
    if "'" in nxt2.text:
        return None
    return f"{_spell_number_body(left_body)} {_spell_number_body(right_body)}"


def _leading_minus(tokens: list[Token], index: int, prepared: str) -> bool:
    if index == 0:
        return True
    prev = tokens[index - 1]
    return all(prepared[i].isspace() for i in range(prev.end, tokens[index].start))


def _load_slash_idioms() -> dict[tuple[str, str], str]:
    global _SLASH_IDIOMS
    if _SLASH_IDIOMS is not None:
        return _SLASH_IDIOMS
    path = files("prengine.text").joinpath("data/slash_idioms.tsv")
    out: dict[tuple[str, str], str] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            out[(row["left"].strip(), row["right"].strip())] = (
                row["spoken"].strip()
            )
    _SLASH_IDIOMS = out
    return _SLASH_IDIOMS


def try_read_plus_after_number(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "number":
        return None
    nxt = tokens[index + 1] if index + 1 < len(tokens) else None
    nxt2 = tokens[index + 2] if index + 2 < len(tokens) else None
    if nxt is None or nxt.kind != "symbol" or nxt.text != "+":
        return None
    if nxt2 is not None and nxt2.kind == "number":
        return None
    body, tail = _split_number_token(tok.text)
    spoken = _attach_suffix(_spell_number_body(body), tail) + " artı"
    return spoken, {index, index + 1}


def try_read_slash_idiom(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "number":
        return None
    slash = tokens[index + 1] if index + 1 < len(tokens) else None
    right = tokens[index + 2] if index + 2 < len(tokens) else None
    if slash is None or slash.kind not in ("punct", "symbol") or slash.text != "/":
        return None
    if right is None or right.kind != "number":
        return None
    left_body, _ = _split_number_token(tok.text)
    right_body, _ = _split_number_token(right.text)
    spoken = _load_slash_idioms().get((left_body, right_body))
    if spoken is None:
        return None
    return spoken, {index, index + 1, index + 2}


def plus_reads_artı(tokens: list[Token], plus_i: int, prepared: str) -> bool:
    if plus_i + 1 >= len(tokens) or tokens[plus_i].kind != "symbol":
        return False
    if tokens[plus_i].text != "+":
        return False
    num = tokens[plus_i + 1]
    if num.kind != "number" or num.start != tokens[plus_i].end:
        return False
    if tokens[plus_i].start == 0:
        body, _ = _split_number_token(num.text)
        if body == "90" or body.startswith("90"):
            return False
        return True
    if prepared[tokens[plus_i].start - 1].isspace():
        return True
    return False


def minus_at_dash(tokens: list[Token], dash_i: int, prepared: str) -> bool:
    if dash_i + 1 >= len(tokens) or tokens[dash_i].kind != "punct":
        return False
    if tokens[dash_i].text != "-":
        return False
    num = tokens[dash_i + 1]
    if num.kind != "number" or num.start != tokens[dash_i].end:
        return False
    if tokens[dash_i].start == 0:
        return True
    return prepared[tokens[dash_i].start - 1].isspace()


def _attach_suffix(spelled: str, suffix: str) -> str:
    if not suffix:
        return spelled
    if not suffix.startswith(("'", "’")):
        return f"{spelled}{suffix}"
    suf_body = suffix[1:]
    last_word = spelled.rsplit(" ", 1)[-1]
    first = lower_tr(suf_body)[:1]
    if last_word == "dört" and first in "aeıioöuü":
        prefix = spelled[: spelled.rfind("dört")]
        return f"{prefix}dörd{suf_body}"
    return spelled + suf_body


def spell_number_token(
    token: Token,
    tokens: list[Token],
    index: int,
    prepared: str,
) -> str:
    times_full = _spell_times_notation(token.text)
    if times_full is not None and re.search(r"[xX]", token.text):
        return times_full

    body, tail = _split_number_token(token.text)

    if tail == "+":
        return _spell_number_body(body) + " artı"

    ule = _ulestirme(body, tail)
    if ule is not None:
        return ule

    if _ordinal_suffix(tail):
        n = _parse_thousands_dots(body) if "." in body else int(body)
        return ordinal_to_words(n)

    if body.isdigit() and _ordinal_context(tokens, index, prepared):
        # "3.Lig" bitişik yazılmış olabilir
        glued = tokens[index + 2].start == tokens[index + 1].end
        return ordinal_to_words(int(body)) + (" " if glued else "")

    ranged = _range_spelled(tokens, index, body)
    if ranged is not None:
        return _attach_suffix(ranged, tail)

    spelled = _spell_number_body(body)
    return _attach_suffix(spelled, tail)


def ordinal_dot_index(tokens: list[Token], index: int, prepared: str) -> int | None:
    if not tokens[index].text.isdigit():
        return None
    if not _ordinal_context(tokens, index, prepared):
        return None
    nxt = tokens[index + 1] if index + 1 < len(tokens) else None
    if nxt and nxt.kind == "punct" and nxt.text == ".":
        return index + 1
    return None


def range_extra_indices(tokens: list[Token], index: int) -> set[int]:
    nxt = tokens[index + 1] if index + 1 < len(tokens) else None
    if nxt is None or nxt.kind != "punct" or nxt.text not in _RANGE_DASH:
        return set()
    nxt2 = tokens[index + 2] if index + 2 < len(tokens) else None
    if nxt2 is None or nxt2.kind != "number":
        return set()
    if "'" in nxt2.text:
        return set()
    return {index + 1, index + 2}


def _frac_body(tok: Token) -> str:
    return _split_number_token(tok.text)[0]


def _next_meaningful(tokens: list[Token], index: int) -> Token | None:
    j = index + 1
    while j < len(tokens) and tokens[j].kind == "punct" and tokens[j].text == ".":
        j += 1
    if j < len(tokens):
        return tokens[j]
    return None


def try_read_colloquial_fraction(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "number":
        return None
    nxt = tokens[index + 1] if index + 1 < len(tokens) else None
    nxt2 = tokens[index + 2] if index + 2 < len(tokens) else None
    if nxt is None or (nxt.kind, nxt.text) not in (
        ("punct", "/"),
        ("symbol", "/"),
    ):
        return None
    if nxt2 is None or nxt2.kind != "number":
        return None
    left = _frac_body(tok)
    right = _frac_body(nxt2)
    after = _next_meaningful(tokens, index + 2)
    if after is None or after.kind != "word":
        return None
    if left == "1" and right == "2":
        return "yarım", {index, index + 1, index + 2}
    if left == "1" and right == "4":
        return "çeyrek", {index, index + 1, index + 2}
    return None


def try_read_bucuk_fraction(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "number" or _frac_body(tok) != "1":
        return None
    one = tokens[index + 1] if index + 1 < len(tokens) else None
    slash = tokens[index + 2] if index + 2 < len(tokens) else None
    two = tokens[index + 3] if index + 3 < len(tokens) else None
    if one is None or one.kind != "number" or _frac_body(one) != "1":
        return None
    if slash is None or (slash.kind, slash.text) not in (
        ("punct", "/"),
        ("symbol", "/"),
    ):
        return None
    if two is None or two.kind != "number" or _frac_body(two) != "2":
        return None
    after = _next_meaningful(tokens, index + 3)
    if after is None or after.kind != "word":
        return None
    return "bir buçuk", {index, index + 1, index + 2, index + 3}


_ARITH_OPS = {
    "+": "artı",
    "=": "eşittir",
    "×": "çarpı",
    "÷": "bölü",
    "*": "çarpı",
}


def _arith_operand(tok: Token) -> str | None:
    if tok.kind != "number":
        return None
    body, tail = _split_number_token(tok.text)
    if tail:
        return None
    return _spell_number_body(body)


def try_read_arithmetic(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    left_tok = tokens[index]
    left = _arith_operand(left_tok)
    if left is None:
        return None
    op_i = index + 1
    if op_i >= len(tokens) or tokens[op_i].kind != "symbol":
        return None
    op_sym = tokens[op_i].text
    op_word = _ARITH_OPS.get(op_sym)
    if op_word is None:
        return None
    right_i = op_i + 1
    if right_i >= len(tokens):
        return None
    right = _arith_operand(tokens[right_i])
    if right is None:
        return None
    skip = {index, op_i, right_i}
    eq_i = right_i + 1
    if (
        eq_i + 1 < len(tokens)
        and tokens[eq_i].kind == "symbol"
        and tokens[eq_i].text == "="
    ):
        result = _arith_operand(tokens[eq_i + 1])
        if result is None:
            return None
        skip |= {eq_i, eq_i + 1}
        spoken = f"{left} {op_word} {right} eşittir {result}"
        return spoken, skip
    if op_sym == "=":
        return None
    spoken = f"{left} {op_word} {right}"
    return spoken, skip


def normalize_numbers_in_text(text: str) -> str:
    if not text:
        return text
    from prengine.text.tokens import prepare_text, tokenize

    prepared = prepare_text(text)
    tokens = tokenize(text)
    if not tokens:
        return text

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

        if (
            tok.kind == "punct"
            and tok.text == "-"
            and i + 1 < len(tokens)
            and tokens[i + 1].kind == "number"
            and minus_at_dash(tokens, i, prepared)
        ):
            num = tokens[i + 1]
            body, tail = _split_number_token(num.text)
            parts.append("eksi " + _attach_suffix(_spell_number_body(body), tail))
            pos = num.end
            skip.add(i + 1)
            i += 2
            continue

        if (
            tok.kind == "number"
            and i + 2 < len(tokens)
            and tokens[i + 1].kind in ("symbol", "punct")
            and tokens[i + 1].text == "/"
            and tokens[i + 2].kind == "number"
        ):
            left = _spell_number_body(_split_number_token(tok.text)[0])
            right = _spell_number_body(_split_number_token(tokens[i + 2].text)[0])
            parts.append(f"{left} bölü {right}")
            skip.add(i + 1)
            skip.add(i + 2)
            pos = tokens[i + 2].end
            i += 3
            continue

        if tok.kind == "number":
            parts.append(spell_number_token(tok, tokens, i, prepared))
            extra = range_extra_indices(tokens, i)
            skip |= extra
            if extra:
                pos = tokens[i + 2].end
            else:
                dot_idx = ordinal_dot_index(tokens, i, prepared)
                if dot_idx is not None:
                    skip.add(dot_idx)
                    pos = tokens[dot_idx].end
                else:
                    pos = tok.end
            i += 1
            continue

        parts.append(tok.text)
        pos = tok.end
        i += 1

    parts.append(prepared[pos:])
    return "".join(parts)