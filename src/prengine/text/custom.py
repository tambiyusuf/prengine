"""Kullanıcının verdiği okunuşlar."""

from __future__ import annotations

import re
from collections.abc import Mapping

from prengine.text.tokens import lower_tr, prepare_text


def apply_custom(text: str, custom_dict: Mapping[str, str] | None) -> str:
    """Sözlükteki yazımları okunuşlarıyla değiştirir; kesmeli ekler yerinde kalır.

    Tamamı büyük anahtar (IT) yalnız büyük yazımı bulur, "it" sözcüğüne dokunmaz.
    Diğer anahtarlarda büyük-küçük harf ayrımı yoktur.
    """
    if not custom_dict:
        return text
    exact: dict[str, str] = {}
    loose: dict[str, str] = {}
    for key, value in custom_dict.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise TypeError("custom_dict anahtarları ve değerleri metin olmalı")
        name = prepare_text(key).strip()
        if not name:
            raise ValueError("custom_dict içinde boş anahtar var")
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
