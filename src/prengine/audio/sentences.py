"""Yazısı çıkarılan kaydı cümle sonlarından böler.

Modelden yalnız yazı istenir, sözcük zamanı gerekmez. Cümle sonları yazıdaki yerlerine
göre sessizliklerle eşlenir, sonra her parça yeniden yazdırılıp eşleşme doğrulanır.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace
from difflib import SequenceMatcher

import numpy as np

from prengine.audio.segment import (
    _MAX_JOIN_SEC,
    Segment,
    Spans,
    _Planner,
    cut,
    make_plan,
    make_segment,
)
from prengine.audio.standardize import Audio
from prengine.audio.transcribe import Transcriber
from prengine.text import normalize_text
from prengine.text.chunk import _sentences

_WINDOW_SEC = 28.0  # modeller en çok 30 saniyelik ses alıyor
_SHORT_WINDOW_SEC = 15.0
_MIN_LETTERS_PER_SEC = 6.0
_LONG_PAUSE_SEC = 1.5
_TOLERANCE_SEC = 0.8
_SKIP_COST = 3.0  # duraksamadan söylenen cümle sonu eşlenmeden geçilir
_SAME_TEXT = 0.8


def _letters(text: str) -> str:
    return re.sub(r"[\W\d_]+", "", normalize_text(text)).lower()


def _same(expected: str, text: str) -> bool:
    """Parçanın yazısı beklenen cümleyi tutuyor ve cümle gibi bitiyor mu?"""
    if not expected or not re.search(r"[.!?…][\"”»')]*$", text) or text.endswith("..."):
        return False
    letters = SequenceMatcher(None, _letters(expected), _letters(text), autojunk=False)
    return letters.ratio() >= _SAME_TEXT


def _match(ends: list[float], cuts: list[float], pauses: list[float]) -> list[int | None]:
    """Cümle sonlarını sessizliklere sırayı bozmadan eşler; ends ve cuts konuşma saniyesidir."""
    rows, cols = len(ends), len(cuts)
    cost = np.full((rows + 1, cols + 1), np.inf)
    cost[0] = 0.0
    take = np.zeros((rows + 1, cols + 1), dtype=bool)
    for i in range(1, rows + 1):
        cost[i, 0] = cost[i - 1, 0] + _SKIP_COST
        for j in range(1, cols + 1):
            skip = min(cost[i, j - 1], cost[i - 1, j] + _SKIP_COST)
            fit = abs(ends[i - 1] - cuts[j - 1]) / _TOLERANCE_SEC - min(pauses[j - 1], 1.0)
            cost[i, j] = min(skip, cost[i - 1, j - 1] + fit)
            take[i, j] = cost[i - 1, j - 1] + fit < skip
    result: list[int | None] = [None] * rows
    i, j = rows, cols
    while i and j:
        if take[i, j]:
            result[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif cost[i, j] == cost[i, j - 1]:
            j -= 1
        else:
            i -= 1
    return result


def _sentence_groups(
    audio: Audio, plan: _Planner, transcribe: Transcriber
) -> list[tuple[int, int, str]]:
    """Cümleleri aralık gruplarına çevirir. Yazısı boş grup, sonu bulunamayan yerdir."""
    spans = plan.spans
    groups: list[tuple[int, int, str]] = []
    first, limit = 0, _WINDOW_SEC
    while first < len(spans):
        last = first
        while last + 1 < len(spans) and plan.length(first, last + 1) <= limit:
            last += 1
        if plan.length(first, last) > _WINDOW_SEC:
            # ara vermeden konuşulmuş, modele sığmaz
            groups.append((first, last, ""))
            first = last + 1
            continue
        closed = last == len(spans) - 1 or plan.gaps[last] >= _LONG_PAUSE_SEC
        text = transcribe(cut(audio, plan.starts[first], plan.ends[last]))
        sentences = _sentences(" ".join(text.split()))
        lengths = np.cumsum([len(_letters(s)) for s in sentences] or [0], dtype=float)
        spoken = np.cumsum([b - a for a, b in spans[first : last + 1]])
        ends = (lengths / max(lengths[-1], 1.0) * spoken[-1]).tolist()
        found = _match(ends[:-1], spoken[:-1].tolist(), plan.gaps[first:last])
        dropped = lengths[-1] < _MIN_LETTERS_PER_SEC * spoken[-1]
        lost = not closed and all(place is None for place in found)
        if limit == _WINDOW_SEC and last > first and (dropped or lost):
            # model uzun pencerede yazıyı yarıda bırakabiliyor
            limit = _SHORT_WINDOW_SEC
            continue
        limit = _WINDOW_SEC
        begin, pending = first, []
        for sentence, place in zip(sentences, [*found, None]):
            pending.append(sentence)
            if place is not None:
                groups.append((begin, first + place, " ".join(pending)))
                begin, pending = first + place + 1, []
        if closed or begin == first:
            groups.append((begin, last, " ".join(pending) if closed else ""))
            begin = last + 1
        first = begin
    return groups


def _written(segment: Segment, transcribe: Transcriber) -> Segment:
    return replace(segment, text=" ".join(transcribe(segment.audio).split()))


def _merge_short(
    plan: _Planner, groups: list[tuple[int, int, str]]
) -> list[tuple[int, int, str]]:
    """Kısa cümleyi yakınındaki cümleyle birleştirir."""
    merged: list[tuple[int, int, str]] = []
    for first, last, text in groups:
        if merged:
            begin, end, before = merged[-1]
            short = min(plan.length(begin, end), plan.length(first, last)) < plan.min_sec
            if (
                short
                and plan.length(begin, last) <= plan.max_sec
                and plan.gaps[end] <= _MAX_JOIN_SEC
            ):
                merged[-1] = (begin, last, f"{before} {text}" if before and text else "")
                continue
        merged.append((first, last, text))
    return merged


def segment_by_sentence(
    audio: Audio,
    transcribe: Transcriber,
    min_sec: float = 2.0,
    max_sec: float = 12.0,
    detector: Callable[[Audio], Spans] | None = None,
) -> list[Segment]:
    """Kaydı cümle sonlarından böler ve her parçanın yazısını verir.

    Sonu doğrulanan parçada sentence True olur. max_sec sınırına sığmayan cümle
    sessizlikten bölünür. transcribe, sesi yazıya çeviren herhangi bir işlev olabilir.
    """
    plan = make_plan(audio, min_sec, max_sec, detector)
    if plan is None:
        return []
    groups = _merge_short(plan, _sentence_groups(audio, plan, transcribe))
    segments = []
    for i, (first, last, expected) in enumerate(groups):
        if plan.length(first, last) > max_sec:
            for part in plan.join_short(plan.split(first, last)):
                segment = make_segment(audio, plan, *part)
                segments.append(segment if segment.reason else _written(segment, transcribe))
            continue
        segment = make_segment(audio, plan, first, last)
        if not segment.reason:
            segment = _written(segment, transcribe)
            whole = _same(expected, segment.text)
            following = groups[i + 1] if i + 1 < len(groups) else None
            if expected and not whole and following:
                # sınır bir sessizlik kaymış olabilir, iki yanı da denenir
                for end in (last - 1, last + 1):
                    if not first <= end < following[1] or plan.length(first, end) > max_sec:
                        continue
                    other = make_segment(audio, plan, first, end)
                    if other.reason:
                        continue
                    other = _written(other, transcribe)
                    if _same(expected, other.text):
                        segment, whole = other, True
                        groups[i + 1] = (end + 1, *following[1:])
                        break
            segment = replace(segment, sentence=whole)
        segments.append(segment)
    return segments
