"""Türkçe metni ses modeline hazırlar, ses kayıtlarından eğitim veri seti üretir.

Başlangıç: prepare(metin, profil). Örnekler ve sık yapılan hatalar, paket klasöründeki
.agents/skills/prengine/SKILL.md dosyasındadır.
"""

from prengine.profiles import Profile, get_profile, list_profiles, prepare
from prengine.text import add_stress, chunk_text, normalize_text, syllabify, to_ipa

__all__ = [
    "__version__",
    "add_stress",
    "chunk_text",
    "get_profile",
    "list_profiles",
    "normalize_text",
    "prepare",
    "Profile",
    "syllabify",
    "to_ipa",
]
__version__ = "0.4.1"