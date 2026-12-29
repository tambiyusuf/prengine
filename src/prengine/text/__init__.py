"""Metin normalizasyonu ve heceleme arayüzü."""

from __future__ import annotations

from prengine.text.chunk import chunk_text
from prengine.text.g2p import word_to_phones
from prengine.text.normalize import normalize_text as normalize_text
from prengine.text.sentence_ipa import to_ipa
from prengine.text.stress import add_stress
from prengine.text.syllables import syllabify

__all__ = ["normalize_text", "to_ipa", "syllabify", "word_to_phones", "add_stress", "chunk_text"]