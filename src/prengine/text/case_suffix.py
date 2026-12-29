"""Kesmeyle yazılmış eki, okunan sözcüğe uydurur: $20'ye → yirmi dolara."""

from __future__ import annotations

from prengine.text.tokens import lower_tr

_VOWELS = "aeıioöuü"
_HARD = "çfhkpsşt"
_WIDE = {**dict.fromkeys("aıou", "a"), **dict.fromkeys("eiöü", "e")}
_NARROW = {"a": "ı", "ı": "ı", "o": "u", "u": "u", "e": "i", "i": "i", "ö": "ü", "ü": "ü"}

# ünsüzden sonraki, ünlüden sonraki biçim; A: a/e, I: ı/i/u/ü, D: d/t
_SHAPES = {
    "yönelme": ("A", "yA"),
    "belirtme": ("I", "yI"),
    "bulunma": ("DA", "DA"),
    "ayrılma": ("DAn", "DAn"),
    "tamlayan": ("In", "nIn"),
    "ile": ("lA", "ylA"),
    "lik": ("lIk", "lIk"),
    "li": ("lI", "lI"),
    "çoğul": ("lAr", "lAr"),
    "bildirme": ("DIr", "DIr"),
    "geçmiş": ("DI", "yDI"),
}


def _forms(shape: str) -> set[str]:
    out = {""}
    for ch in shape:
        choices = {"A": "ae", "I": "ıiuü", "D": "dt"}.get(ch, ch)
        out = {head + c for head in out for c in choices}
    return out


_KIND = {form: kind for kind, shapes in _SHAPES.items() for s in shapes for form in _forms(s)}


def is_case_suffix(text: str) -> bool:
    return text in _KIND


def attach_case(stem: str, suffix: str) -> str:
    """Tanınmayan ek yazıldığı gibi bitişir."""
    kind = _KIND.get(suffix)
    word = lower_tr(stem)
    vowel = next((c for c in reversed(word) if c in _VOWELS), None)
    if kind is None or vowel is None:
        return stem + suffix
    out = ""
    for ch in _SHAPES[kind][word[-1] in _VOWELS]:
        if ch == "A":
            ch = vowel = _WIDE[vowel]
        elif ch == "I":
            ch = vowel = _NARROW[vowel]
        elif ch == "D":
            ch = "t" if (word + out)[-1] in _HARD else "d"
        out += ch
    return stem + out
