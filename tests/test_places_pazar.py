"""places.tsv büyütülünce günlük sözcükler etkilenmemeli."""

from __future__ import annotations

from prengine.text.stress import stressed_syllable
from prengine.text.tokens import tokenize

_CUMLE = "Pazar günü kale önünde araç bekledik."
_BEKLENEN = [1, 1, 1, 2, 1, 2]


def test_pazar_cumlesi_vurgusu_degmez():
    got = [stressed_syllable(p.text) for p in tokenize(_CUMLE) if p.kind == "word"]
    assert got == _BEKLENEN