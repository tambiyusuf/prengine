"""Kullanıcının verdiği okunuşlar."""

from __future__ import annotations

import re
from collections.abc import Mapping

from prengine.text.errors import (
    custom_dict_empty_key_error,
    custom_dict_type_error,
    require_custom_dict,
    require_text,
)
from prengine.text.tokens import lower_tr, prepare_text


def apply_custom(text: str, custom_dict: Mapping[str, str] | None) -> str:
    """Sözlükteki yazımları okunuşlarıyla değiştirir; kesmeli ekler yerinde kalır.

    Tamamı büyük anahtar (IT) yalnız büyük yazımı bulur, "it" sözcüğüne dokunmaz.
    Diğer anahtarlarda büyük-küçük harf ayrımı yoktur.
    """
    text = require_text(text, what="custom_dict uygulaması")
    custom_dict = require_custom_dict(custom_dict, what="custom_dict")
    if not custom_dict:
        return text
    exact: dict[str, str] = {}
    loose: dict[str, str] = {}
    for key, value in custom_dict.items():
        if not isinstance(key, str):
            raise custom_dict_type_error(key, kind="anahtarı")
        if not isinstance(value, str):
            raise custom_dict_type_error(value, kind="değeri")
        name = prepare_text(key).strip()
        if not name:
            raise custom_dict_empty_key_error()
        exact[name] = value
        if name != name.upper():
            # hem Türkçe hem İngilizce küçültme: "Wifi" → "WIFI"
            loose[lower_tr(name)] = value
            loose[name.lower()] = value

    text = prepare_text(text)
    names = sorted({*exact, *loose}, key=len, reverse=True)
    pattern = "|".join(
        re.escape(n).replace("i", "[iİI]").replace("ı", "[ıI]") for n in names
    )

    def replace(m: re.Match[str]) -> str:
        found = m.group(0)
        for table, form in (
            (exact, found),
            (loose, lower_tr(found)),
            (loose, found.lower()),
        ):
            if form in table:
                return table[form]
        return found

    return re.sub(rf"(?<!\w)(?:{pattern})(?!\w)", replace, text, flags=re.IGNORECASE)
