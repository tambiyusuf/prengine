"""Ses yüksekliği ölçümü (ITU-R BS.1770-4, LUFS)."""

from __future__ import annotations

import math

import numpy as np

_CELL_SEC = 0.1  # 0,4 saniyelik bloklar 0,1 saniye kayar
_CHUNK = 1 << 18
_ABSOLUTE_GATE = -70.0
_RELATIVE_GATE = -10.0


def _biquads(rate: int) -> list[tuple[list[float], list[float]]]:
    """K ağırlığı: tiz rafı ve alçak kesen süzgeç, her örnekleme hızı için."""
    k = math.tan(math.pi * 1681.974450955533 / rate)
    q = 0.7071752369554196
    vh = 10 ** (3.999843853973347 / 20)
    vb = vh**0.4996667741545416
    a0 = 1 + k / q + k * k
    shelf = (
        [
            (vh + vb * k / q + k * k) / a0,
            2 * (k * k - vh) / a0,
            (vh - vb * k / q + k * k) / a0,
        ],
        [1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0],
    )
    q = 0.5003270373238773
    k = math.tan(math.pi * 38.13547087602444 / 48000)
    standard = 1 + k / q + k * k
    k = math.tan(math.pi * 38.13547087602444 / rate)
    a0 = 1 + k / q + k * k
    # standart 48 kHz için yazılmış, diğer hızlarda kazanç ona eşitlenir
    b0 = standard / a0
    high_pass = (
        [b0, -2 * b0, b0],
        [1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0],
    )
    return [shelf, high_pass]


def _impulse(rate: int) -> np.ndarray:
    """İki süzgecin birleşik yanıtı; yarım saniyede tamamen söner."""
    size = 1 << math.ceil(math.log2(rate))
    z = np.exp(-2j * np.pi * np.arange(size // 2 + 1) / size)
    response = np.ones_like(z)
    for b, a in _biquads(rate):
        response *= (b[0] + b[1] * z + b[2] * z**2) / (a[0] + a[1] * z + a[2] * z**2)
    return np.fft.irfft(response, size)[: rate // 2]


def _weighted_chunks(samples: np.ndarray, rate: int):
    """Süzülmüş sesi parça parça verir, uzun kayıtta bellek şişmez."""
    taps = _impulse(rate)
    size = 1 << math.ceil(math.log2(_CHUNK + len(taps)))
    spectrum = np.fft.rfft(taps, size)
    lead = len(taps) - 1
    for start in range(0, len(samples), _CHUNK):
        begin = max(0, start - lead)
        part = samples[begin : start + _CHUNK].astype(np.float64)
        out = np.fft.irfft(np.fft.rfft(part, size) * spectrum, size)
        yield out[start - begin : len(part)]


def _to_lufs(power: float) -> float:
    return -0.691 + 10 * math.log10(power) if power > 0 else -math.inf


def measure_loudness(samples: np.ndarray, sample_rate: int) -> float:
    """Tek kanallı sesin LUFS değeri; sessizlikte -inf.

    0,4 saniyeden kısa seste tek blok ölçülür, eşik uygulanmaz.
    """
    if len(samples) == 0:
        return -math.inf
    cell = round(sample_rate * _CELL_SEC)
    if len(samples) < 4 * cell:
        total = sum(float(np.sum(c * c)) for c in _weighted_chunks(samples, sample_rate))
        return _to_lufs(total / len(samples))

    energy = np.zeros(len(samples) // cell)
    position = 0
    for chunk in _weighted_chunks(samples, sample_rate):
        index = np.arange(position, position + len(chunk)) // cell
        sums = np.bincount(index - index[0], weights=chunk * chunk)
        known = sums[: max(0, len(energy) - index[0])]
        energy[index[0] : index[0] + len(known)] += known
        position += len(chunk)

    blocks = np.convolve(energy, np.ones(4), "valid") / (4 * cell)
    loud = blocks[blocks > 10 ** ((_ABSOLUTE_GATE + 0.691) / 10)]
    if len(loud) == 0:
        return -math.inf
    gate = float(loud.mean()) * 10 ** (_RELATIVE_GATE / 10)
    return _to_lufs(float(loud[loud > gate].mean()))
