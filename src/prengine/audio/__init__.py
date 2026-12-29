"""Ses kayıtlarını veri setine hazırlama. Kurulum: pip install "prengine[audio]"."""

try:
    import av  # noqa: F401
    import numpy  # noqa: F401
except ImportError as hata:
    raise ImportError(
        f"Ses işlevleri çalışamadı, {hata.name} paketi yüklenemedi ({hata}). "
        'Kurmak için: pip install "prengine[audio]"'
    ) from hata

from prengine.audio.loudness import measure_loudness
from prengine.audio.segment import Segment, detect_speech, segment_audio
from prengine.audio.standardize import Audio, save_wav, standardize_audio

__all__ = [
    "Audio",
    "Segment",
    "detect_speech",
    "measure_loudness",
    "save_wav",
    "segment_audio",
    "standardize_audio",
]
