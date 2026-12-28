"""Telefon numarası biçimi; boşlukla ayrılmış gruplarda."""

from __future__ import annotations

import re

from prengine.text.numbers import _split_number_token, int_to_words
from prengine.text.tokens import Token

_PHONE_CHUNK = re.compile(r"^0\d{3}$")


def _leading_group(tok: Token) -> str | None:
    body, _tail = _split_number_token(tok.text)
    if not body.isdigit():
        return None
    if _PHONE_CHUNK.fullmatch(body):
        return f"sıfır {int_to_words(int(body[1:]))}"
    if len(body) == 3 and body.isdigit():
        return int_to_words(int(body))
    return None


def _read_phone_tail(tokens: list[Token], index: int) -> tuple[str, set[int]] | None:
    first = _leading_group(tokens[index])
    if first is None:
        return None
    chunks: list[str] = [first]
    j = index + 1
    if j >= len(tokens) or tokens[j].kind != "number":
        return None
    mid_body, _ = _split_number_token(tokens[j].text)
    if len(mid_body) != 3:
        return None
    chunks.append(int_to_words(int(mid_body)))
    j += 1
    if j >= len(tokens) or tokens[j].kind != "number":
        return None
    last_body, _ = _split_number_token(tokens[j].text)
    if len(last_body) == 4:
        chunks.append(int_to_words(int(last_body[:2])))
        chunks.append(int_to_words(int(last_body[2:])))
        j += 1
    elif len(last_body) == 2 and j + 1 < len(tokens) and tokens[j + 1].kind == "number":
        chunks.append(int_to_words(int(last_body)))
        j += 1
        tail_body, _ = _split_number_token(tokens[j].text)
        if len(tail_body) != 2:
            return None
        chunks.append(int_to_words(int(tail_body)))
        j += 1
    else:
        return None
    if len(chunks) != 4:
        return None
    return " ".join(chunks), set(range(index, j))


def try_read_phone(
    tokens: list[Token],
    index: int,
    prepared: str,
) -> tuple[str, set[int]] | None:
    tok = tokens[index]
    if tok.kind != "number":
        return None
    body, _ = _split_number_token(tok.text)
    if not _PHONE_CHUNK.fullmatch(body):
        return None
    return _read_phone_tail(tokens, index)


def try_read_intl_phone(
    tokens: list[Token],
    index: int,
) -> tuple[str, set[int]] | None:
    if tokens[index].kind != "symbol" or tokens[index].text != "+":
        return None
    if index + 1 >= len(tokens) or tokens[index + 1].kind != "number":
        return None
    if tokens[index + 1].text != "90":
        return None
    tail = _read_phone_tail(tokens, index + 2)
    if tail is None:
        return None
    spoken = f"artı {int_to_words(90)} {tail[0]}"
    return spoken, tail[1] | {index, index + 1}