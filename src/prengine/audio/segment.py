"""Uzun kaydı sessizliklerden böler. Parça sınırı nefes arasıdır, her zaman cümle sonu değildir."""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from prengine.audio.standardize import Audio

_log = logging.getLogger(__name__)

# konuşma olan yerlerin başlangıç ve bitiş saniyeleri
Spans = list[tuple[float, float]]

_FRAME_SEC = 0.02
_BAND = (100, 6000)  # konuşmanın bandı, uğultu ve tıslama dışarıda kalır
_WINDOW_SEC = 10  # taban gürültüsü bu kadarlık çevreden ölçülür
_MIN_RANGE_DB = 12.0  # ses tabandan bu kadar ayrılmıyorsa konuşma sayılmaz
_FAR_BELOW_DB = 40.0
_MIN_SPEECH_SEC = 0.15  # tek başına duran daha kısa ses tıkırtıdır
_MIN_CUT_SEC = 0.2  # daha kısa boşluk sözcük içinde de olabilir
_PAUSE_SEC = 0.6  # bu kadar susunca yeni parça başlar
_MAX_JOIN_SEC = 1.0
_PAD_SEC = 0.15


@dataclass(frozen=True, eq=False)
class Segment:
    """Kaydın bir parçası. reason boşsa parça kullanılabilir, doluysa neden elendiğini söyler.

    text ve sentence yalnız segment_by_sentence ile dolar; sentence, parçanın cümle sonunda
    bittiğini söyler.
    """

    audio: Audio
    start: float
    end: float
    reason: str = ""
    text: str = ""
    sentence: bool = False

    @property
    def duration(self) -> float:
        return self.end - self.start


def _levels(audio: Audio) -> tuple[np.ndarray, float]:
    """20 milisaniyelik çerçevelerin konuşma bandındaki düzeyi (dB) ve çerçeve süresi."""
    size = round(audio.sample_rate * _FRAME_SEC)
    count = len(audio.samples) // size
    window = np.hanning(size)
    freqs = np.fft.rfftfreq(size, 1 / audio.sample_rate)
    band = (freqs >= _BAND[0]) & (freqs <= _BAND[1])
    power = np.empty(count)
    for i in range(0, count, 20000):
        frames = audio.samples[i * size : min(count, i + 20000) * size].reshape(-1, size)
        spectrum = np.fft.rfft(frames * window, axis=1)[:, band]
        power[i : i + len(frames)] = np.sum(np.abs(spectrum) ** 2, axis=1)
    # tam sessiz yerler tabanı uçuruma çekmesin
    return np.maximum(10 * np.log10(power * 4 / size**2 + 1e-10), -75.0), size / audio.sample_rate


def _around(levels: np.ndarray, step: float, percent: float) -> np.ndarray:
    """Her çerçeve için çevresindeki düzeylerin yüzdelik değeri."""
    half = round(_WINDOW_SEC / step / 2)
    centers = np.arange(0, len(levels) + half, max(1, half // 10))
    values = [np.percentile(levels[max(0, c - half) : c + half], percent) for c in centers]
    return np.interp(np.arange(len(levels)), centers, values)


def detect_speech(audio: Audio) -> Spans:
    """Konuşma olan yerleri ses düzeyinden bulur.

    Eşik çevredeki gürültüye göre değişir. Konuşmayı müzikten ayırmaz.
    """
    levels, step = _levels(audio)
    if len(levels) == 0:
        return []
    floor = _around(levels, step, 5)
    spread = _around(levels, step, 95) - floor
    threshold = floor + np.clip(0.3 * spread, 6.0, 14.0)
    # uzun aralardaki nefes ve hışırtı konuşma sayılmaz
    threshold = np.maximum(threshold, np.percentile(levels, 95) - _FAR_BELOW_DB)
    speech = (levels > threshold) & (spread > _MIN_RANGE_DB)

    edges = np.flatnonzero(np.diff(np.concatenate(([0], speech.astype(np.int8), [0]))))
    spans = [(float(a * step), float(b * step)) for a, b in zip(edges[::2], edges[1::2])]
    return [(a, b) for a, b in _clean(spans, audio.duration) if b - a >= _MIN_SPEECH_SEC]


def _clean(spans: Spans, duration: float) -> Spans:
    """Sıraya koyar, kayda sığdırır, kesmeye yetmeyen boşlukları kapatır."""
    clean: Spans = []
    for start, end in sorted(spans):
        start, end = max(0.0, start), min(end, duration)
        if end <= start:
            continue
        if clean and start - clean[-1][1] < _MIN_CUT_SEC - 1e-9:
            clean[-1] = (clean[-1][0], max(clean[-1][1], end))
        else:
            clean.append((start, end))
    return clean


class _Planner:
    """Konuşma aralıklarını süre sınırına uyan gruplara ayırır. Grup: ilk ve son aralığın sırası."""

    def __init__(self, spans: Spans, duration: float, min_sec: float, max_sec: float) -> None:
        self.spans = spans
        self.min_sec = min_sec
        self.max_sec = max_sec
        self.gaps = [b[0] - a[1] for a, b in zip(spans, spans[1:])]
        # iki yanda biraz sessizlik kalır, komşu parçalar aynı sesi paylaşmaz
        edges = [2 * spans[0][0], *self.gaps, 2 * (duration - spans[-1][1])]
        pads = [min(_PAD_SEC, gap / 2) for gap in edges]
        self.starts = [s - pad for (s, _), pad in zip(spans, pads)]
        self.ends = [e + pad for (_, e), pad in zip(spans, pads[1:])]

    def length(self, first: int, last: int) -> float:
        return self.ends[last] - self.starts[first]

    def split(self, first: int, last: int) -> list[tuple[int, int]]:
        """Sığmayan grubu en uzun sessizlikten böler, kırpıntı bırakmayan yeri yeğler."""
        done: list[tuple[int, int]] = []
        waiting = [(first, last)]
        while waiting:
            first, last = waiting.pop()
            if first == last or self.length(first, last) <= self.max_sec:
                done.append((first, last))
                continue
            cuts = range(first, last)
            good = [
                i
                for i in cuts
                if min(self.length(first, i), self.length(i + 1, last)) >= self.min_sec
            ]
            cut = max(good or cuts, key=lambda i: self.gaps[i])
            waiting += [(cut + 1, last), (first, cut)]
        return done

    def join_short(self, groups: list[tuple[int, int]]) -> list[tuple[int, int]]:
        """Kısa kalan grubu, sınırı aşmıyorsa en yakın komşusuna ekler."""
        joined: list[tuple[int, int]] = []
        waiting = groups[::-1]
        while waiting:
            first, last = waiting.pop()
            if self.length(first, last) >= self.min_sec:
                joined.append((first, last))
                continue
            before = after = math.inf
            if joined and self.length(joined[-1][0], last) <= self.max_sec:
                before = self.gaps[first - 1]
            if waiting and self.length(first, waiting[-1][1]) <= self.max_sec:
                after = self.gaps[last]
            if min(before, after) > _MAX_JOIN_SEC:
                joined.append((first, last))
            elif before <= after:
                joined[-1] = (joined[-1][0], last)
            else:
                # sonraki grupla birleşince hâlâ kısaysa yeniden bakılır
                waiting[-1] = (first, waiting[-1][1])
        return joined

    def groups(self) -> list[tuple[int, int]]:
        groups: list[tuple[int, int]] = []
        first = 0
        for i in range(len(self.spans)):
            if i == len(self.gaps) or self.gaps[i] >= _PAUSE_SEC:
                groups += self.split(first, i)
                first = i + 1
        return self.join_short(groups)


def _text(seconds: float) -> str:
    return f"{seconds:g}".replace(".", ",")


def cut(audio: Audio, start: float, end: float) -> Audio:
    a, b = round(start * audio.sample_rate), round(end * audio.sample_rate)
    return Audio(audio.samples[a:b], audio.sample_rate, audio.source)


def _check(min_sec: float, max_sec: float) -> None:
    if not (math.isfinite(min_sec) and min_sec >= 0):
        raise ValueError(
            f"min_sec {min_sec} olamaz, 0 ya da daha büyük bir saniye değeri olmalı: "
            "bundan kısa parçalar elenir. Konuşma için 2 uygundur."
        )
    if not (math.isfinite(max_sec) and max_sec > min_sec):
        raise ValueError(
            f"max_sec {max_sec} olamaz, min_sec değerinden ({min_sec}) büyük olmalı: "
            "yoksa hiçbir parça iki sınıra birden uymaz. Konuşma için 12 uygundur."
        )


def make_plan(
    audio: Audio, min_sec: float, max_sec: float, detector: Callable[[Audio], Spans] | None
) -> _Planner | None:
    """Konuşma aralıklarını bulur; konuşma yoksa uyarır ve None döner."""
    _check(min_sec, max_sec)
    spans = _clean((detector or detect_speech)(audio), audio.duration)
    if not spans:
        _log.warning(
            "%s: kayıtta konuşma bulunamadı, parça çıkmadı. Kayıt sessiz ya da konuşma "
            "gürültüden ayrılamayacak kadar kısık olabilir. Dinleyip doğru dosyayı verdiğinizi "
            "kontrol edin.",
            audio.source or "ses",
        )
        return None
    return _Planner(spans, audio.duration, min_sec, max_sec)


def make_segment(audio: Audio, plan: _Planner, first: int, last: int) -> Segment:
    """Gruptan parça yapar, sınıra uymuyorsa nedenini yazar."""
    start, end = plan.starts[first], plan.ends[last]
    extra = end - start - plan.max_sec
    if 0 < extra <= end - start - (plan.spans[last][1] - plan.spans[first][0]):
        # yalnız kenar sessizliği yüzünden aşıyorsa kenarlar kısalır
        before, after = plan.spans[first][0] - start, end - plan.spans[last][1]
        head = min(max(extra / 2, extra - after), before)
        start, end = start + head, end - (extra - head)
    reason = ""
    if end - start < plan.min_sec:
        length = math.floor((end - start) * 10) / 10
        reason = (
            f"{_text(length)} sn sürüyor, en az {_text(plan.min_sec)} sn isteniyor ve "
            "birleşebileceği yakın bir parça yok"
        )
    elif end - start > plan.max_sec + 1e-6:
        length = math.ceil((end - start) * 10) / 10
        reason = (
            f"{_text(length)} sn ara vermeden konuşulmuş, en çok {_text(plan.max_sec)} sn "
            "isteniyor ve sözcük kesmeden bölünecek bir sessizlik yok"
        )
    return Segment(cut(audio, start, end), start, end, reason)


def segment_audio(
    audio: Audio,
    min_sec: float = 2.0,
    max_sec: float = 12.0,
    detector: Callable[[Audio], Spans] | None = None,
) -> list[Segment]:
    """Kaydı sessizliklerden min_sec ile max_sec arasında parçalara böler.

    Sınıra uymayan parçalar da listede durur, reason alanı nedenini söyler.
    detector, konuşma aralıklarını saniye olarak veren başka bir algılayıcı olabilir.
    """
    plan = make_plan(audio, min_sec, max_sec, detector)
    if plan is None:
        return []
    return [make_segment(audio, plan, first, last) for first, last in plan.groups()]
