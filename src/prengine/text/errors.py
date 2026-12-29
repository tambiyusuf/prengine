"""Ortak hata ve uyarı metinleri."""

from __future__ import annotations

import warnings
from collections.abc import Mapping
from typing import Any

_TEXT_HINT = "str türünde bir değer verin."
_DICT_HINT = "örnek: {'Nvidia': 'envidya'}"
_DICT_FILE_HINT = "her satır yazım<sekme>okunuş biçiminde UTF-8 TSV olmalı (örnek: Nvidia<TAB>envidya)"
_STRICT_COZUM = (
    "Sembolü metinden çıkarın, custom_dict ile okunuş verin ya da strict=False kullanın."
)


def require_text(value: Any, *, what: str) -> str:
    if isinstance(value, str):
        return value
    raise TypeError(
        f"{what}: metin bekleniyor, {type(value).__name__} geldi; {_TEXT_HINT}"
    )


def require_custom_dict(
    custom_dict: Any,
    *,
    what: str,
) -> Mapping[str, str] | None:
    if custom_dict is None:
        return None
    if isinstance(custom_dict, Mapping):
        return custom_dict
    raise TypeError(
        f"{what}: custom_dict sözlük bekleniyor, {type(custom_dict).__name__} geldi; "
        f"{{'yazım': 'okunuş'}} biçiminde bir sözlük verin."
    )


def custom_dict_type_error(key_or_val: Any, *, kind: str) -> TypeError:
    return TypeError(
        f"custom_dict {kind} metin olmalı: {key_or_val!r} ({type(key_or_val).__name__}); "
        f"{_DICT_HINT}"
    )


def custom_dict_empty_key_error() -> ValueError:
    return ValueError(
        f"custom_dict içinde boş anahtar var; her anahtar boş olmayan bir yazım olmalı; "
        f"{_DICT_HINT}"
    )


def dict_file_missing(path: str) -> FileNotFoundError:
    return FileNotFoundError(
        f"sözlük dosyası bulunamadı: {path}; {_DICT_FILE_HINT}"
    )


def dict_file_no_tab(path: str, line_no: int) -> ValueError:
    return ValueError(
        f"sözlük dosyası {path}, satır {line_no}: sekme yok; {_DICT_FILE_HINT}"
    )


def chunk_max_chars_error(max_chars: int) -> ValueError:
    return ValueError(
        f"chunk_text: max_chars en az 1 olmalı, {max_chars!r} geldi; "
        f"örneğin max_chars=250 kullanın."
    )


def prepare_symbol_error(
    bad: list[tuple[str, int]],
    profile_name: str,
) -> ValueError:
    parcalar = ", ".join(f"{ch!r} konum {konum}" for ch, konum in bad)
    return ValueError(
        f"prepare ({profile_name}): izin verilmeyen sembol: {parcalar}. {_STRICT_COZUM}"
    )


def warn_prepare_symbols_skipped(
    bad: list[tuple[str, int]],
    profile_name: str,
) -> None:
    if not bad:
        return
    total = len(bad)
    ilk = bad[:5]
    parcalar = ", ".join(f"{ch!r} konum {konum}" for ch, konum in ilk)
    semboller = f"{parcalar} (toplam {total})" if total > 5 else parcalar
    warnings.warn(
        f"prepare ({profile_name}): atlanan semboller: {semboller}. "
        f"Hata almak için strict=True kullanın; "
        f"sembolü metinden çıkarın, custom_dict ile okunuş verin ya da strict=False ile bırakın.",
        UserWarning,
        stacklevel=3,
    )