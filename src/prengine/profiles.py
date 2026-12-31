"""Modele özel metin hazırlama; çekirdek modele bakmaz."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from prengine.text import normalize_text, to_ipa
from prengine.text.custom import apply_custom
from prengine.text.errors import (
    prepare_symbol_error,
    require_custom_dict,
    require_text,
    warn_prepare_symbols_skipped,
)
from prengine.text.foreign import drop_unknown, unknown_symbols
from prengine.text.g2p import core_phoneme_tokens

InputKind = Literal["text", "phoneme"]

_CORE_UNITS = core_phoneme_tokens()


def _chars_from_units(units: frozenset[str]) -> frozenset[str]:
    out: set[str] = set()
    for unit in units:
        out.update(unit)
    return frozenset(out)


_CORE_CHARS = _chars_from_units(_CORE_UNITS)

# hexgrad/Kokoro-82M config.json vocab (thewh1teagle/kokoro-onnx aynı)
_KOKORO_SOURCE = frozenset(
    ";:,.!?—…\"()“” ʣʥʦʨABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    "ɑɐɒæβɔɕçɖðʤəɚɛɜɟɡɥɨɪʝɯɰŋɳɲɴøɸθœɹɾɻʁɽʂʃʈʧʊʋʌɣɤχʎʒʔˈˌːʰʲ"
)

# OHF-Voice/piper1-gpl DEFAULT_PHONEME_ID_MAP anahtarları
_PIPER_SOURCE = frozenset(
    " _^$!\"(),-.:;?abcdefghijklmnopqrstuvwxyzæçðøŋœɐɑɒɓɔɕɖɗɘəɚɛɜɞɟɠɡɢɣɤɥɦɧɨɪɫɬɭɮɯɰɱɲɳɴɵɶɸɹɺɻɽɾʀʁʂʃʄʈʉʊʋʌʍʎʏʐʑʒʔʕʘʙʛʜʝʟʡʢʲˈˌːˑ˞βθχᵻg"
)

# yl4579/StyleTTS2 text_utils.py symbols (pad hariç)
_STYLETTS2_SOURCE = frozenset(
    ";:,.!?¡¿—…\"«»“” ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    "ɑɐɒæɓʙβɔɕçɗɖðʤəɘɚɛɜɝɞɟʄɡɠɢʛɦɧħɥʜɨɪʝɭɬɫɮʟɱɯɰŋɳɲɴøɵɸθœɶʘɹɺɾɻʀʁɽʂʃʈʧʉʊʋⱱʌɣɤʍχʎʏʑʐʒʔʡʕʢǀǁǂǃˈˌːˑʼʴʰʱʲʷˠˤ˞↓↑→↗↘̩ᵻ"
)

_ELLIPSIS = "\u2026"
_DOT = "."

_KOKORO_MAP: Mapping[str, str] = {"dʒ": "ʤ", "tʃ": "ʧ"}
_PIPER_MAP: Mapping[str, str] = {_ELLIPSIS: _DOT}

_KOKORO_ALLOWED = _chars_from_units(
    (_CORE_UNITS - {"dʒ", "tʃ"}) | {"ʤ", "ʧ"}
) & _KOKORO_SOURCE

_STYLETTS2_ALLOWED = _CORE_CHARS & _STYLETTS2_SOURCE

_PIPER_ALLOWED = frozenset(
    ((_CORE_CHARS - {_ELLIPSIS}) | {_DOT}) & _PIPER_SOURCE
)


@dataclass(frozen=True)
class Profile:
    name: str
    input: InputKind
    stress: bool
    symbol_map: Mapping[str, str]
    allowed: frozenset[str] | None
    sample_rate: int
    source: str
    # dışa aktarırken kullanılan dosya düzeni
    export_format: str = "huggingface"


_PROFILES: dict[str, Profile] = {
    "kokoro": Profile(
        name="kokoro",
        input="phoneme",
        stress=True,
        symbol_map=_KOKORO_MAP,
        allowed=_KOKORO_ALLOWED,
        sample_rate=24000,
        source="hexgrad/Kokoro-82M config.json vocab",
        export_format="styletts2",
    ),
    "styletts2": Profile(
        name="styletts2",
        input="phoneme",
        stress=True,
        symbol_map={},
        allowed=_STYLETTS2_ALLOWED,
        sample_rate=24000,
        source="yl4579/StyleTTS2 text_utils.py",
        export_format="styletts2",
    ),
    "piper": Profile(
        name="piper",
        input="phoneme",
        stress=True,
        symbol_map=_PIPER_MAP,
        allowed=_PIPER_ALLOWED,
        sample_rate=22050,
        source="OHF-Voice/piper1-gpl phoneme_ids.py DEFAULT_PHONEME_ID_MAP",
        export_format="piper",
    ),
    "vits": Profile(
        name="vits",
        input="phoneme",
        stress=False,
        symbol_map={},
        allowed=None,
        sample_rate=22050,
        source="kullanıcı sembol listesi",
        export_format="coqui",
    ),
    "f5tts": Profile(
        name="f5tts",
        input="text",
        stress=False,
        symbol_map={},
        allowed=None,
        sample_rate=24000,
        source="SWivid/F5-TTS F5TTS_v1_Base.yaml target_sample_rate",
        export_format="f5tts",
    ),
    "xtts": Profile(
        name="xtts",
        input="text",
        stress=False,
        symbol_map={},
        allowed=None,
        sample_rate=22050,
        source="coqui-ai/TTS xtts.py input_sample_rate",
        export_format="coqui",
    ),
}


def list_profiles() -> tuple[str, ...]:
    return tuple(sorted(_PROFILES))


def get_profile(name: str) -> Profile:
    key = name.strip().lower()
    hit = _PROFILES.get(key)
    if hit is None:
        gecerli = ", ".join(list_profiles())
        msg = f"bilinmeyen profil: {name!r}; geçerli adlar: {gecerli}"
        raise ValueError(msg)
    return hit


def _apply_symbol_map(text: str, symbol_map: Mapping[str, str]) -> str:
    if not symbol_map:
        return text
    out = text
    for src, dst in symbol_map.items():
        out = out.replace(src, dst)
    return out


def _invalid_symbols(text: str, allowed: frozenset[str]) -> list[tuple[str, int]]:
    bad: list[tuple[str, int]] = []
    for i, ch in enumerate(text):
        if ch not in allowed:
            bad.append((ch, i))
    return bad


def prepare(
    text: str,
    profile: str | Profile,
    *,
    custom_dict: Mapping[str, str] | None = None,
    strict: bool = False,
) -> str:
    """Metni modele hazırlar.

    Okunamayan işaretler atlanır; strict=True ise hepsi tek ValueError ile bildirilir.
    """
    text = require_text(text, what="prepare")
    require_custom_dict(custom_dict, what="prepare")
    prof = get_profile(profile) if isinstance(profile, str) else profile
    skipped: list[tuple[str, int]] = []
    text = apply_custom(text, custom_dict)
    if strict:
        bad = unknown_symbols(text)
        if bad:
            raise prepare_symbol_error(bad, prof.name)
    else:
        skipped.extend(unknown_symbols(text))
    text = drop_unknown(text)
    if prof.input == "text":
        out = normalize_text(text)
    else:
        out = to_ipa(text, stress=prof.stress)
    out = _apply_symbol_map(out, prof.symbol_map)
    if prof.allowed is not None:
        bad = _invalid_symbols(out, prof.allowed)
        if bad:
            if strict:
                raise prepare_symbol_error(bad, prof.name)
            skipped.extend(bad)
            out = "".join(ch for ch in out if ch in prof.allowed)
    if not strict:
        warn_prepare_symbols_skipped(skipped, prof.name)
    return out
