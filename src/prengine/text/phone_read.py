"""Telefon numarası biçimi; yalnız boşlukla ayrılmış gruplarda."""

from __future__ import annotations

import re

from prengine.text.numbers import _split_number_token, int_to_words
from prengine.text.tokens import Token

_PHONE_CHUNK = re.compile(r"^0\d{3}$")


def _chunk_words(tok: Token) -> str | None:
    body, _tail = _split_number_token(tok.text)
    if not body.isdigit():
        return None
    if body.startswith("0") and len(body) == 4:
        return f"sıfır {int_to_words(int(body[1:]))}"
    if len(body) == 3:
        return int_to_words(int(body))
    if len(body) == 2:
        return int_to_words(int(body))
    return None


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

    j = index + 1
    first = _chunk_words(tok)
    if first is None:
        return None
    chunks: list[str] = [first]
    while j < len(tokens):
        nxt = tokens[j]
        if nxt.kind != "number":
            break
        part = _chunk_words(nxt)
        if part is None:
            break
        b2, _ = _split_number_token(nxt.text)
        if len(b2) == 3 and j == index + 1:
            chunks.append(part)
            j += 1
            continue
        if len(b2) == 2:
            chunks.append(part)
            j += 1
            if j - index >= 4:
                break
            continue
        break

    if j <= index + 1:
        return None
    if len(chunks) != 4:
        return None

    spoken = " ".join(chunks)
    return spoken, set(range(index, j))