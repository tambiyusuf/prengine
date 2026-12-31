"""Yazısı sese uymayan parçaları bulur. Hiçbir dosyayı silmez, yalnız nedenini söyler.

Yazıya ve süreye bakar; ses paketi ya da model gerekmez. Tek sözcüklük yanlışları göremez.
"""

from __future__ import annotations

import csv
import os
import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from statistics import median

from prengine.manifest import Record
from prengine.text import normalize_text
from prengine.text.tokens import lower_tr

REVIEW_NAME = "kontrol.tsv"
KEEP, DROP = "tut", "at"

# konuşmacının olağan hızını bilmek için gereken parça sayısı
_ENOUGH = 20
# bundan kısa parçada susma payı büyüktür, "Evet, tamam." yavaş görünür
_SHORT_SEC = 3.0
_COLUMNS = ("id", "karar", "neden", "sure", "yazi")
# konuşma tanıma modellerinin sessizlikte ya da kaydın sonunda uydurduğu kalıplar
_FILLERS = (
    r"(?:izlediğiniz|dinlediğiniz|seyrettiğiniz) için (?:çok )?teşekkür",
    r"\baltyazı:? ?m\.? ?k\b",
    r"^altyazı\b",
    r"\babone ol",
    r"\bbeğenmeyi\b.*\bunutmayın",
    r"\bbir sonraki videoda\b",
)
_FILLER = re.compile("|".join(_FILLERS))
_SOUND_TAG = re.compile(r"\[[^\]]*\]|\*[^*]+\*|[♪♫][^♪♫]*[♪♫]?|^\s*\([^)]*\)\W*$")
_STUTTER = re.compile(r"([^\W\d_]{1,4}?)\1{5,}")


@dataclass(frozen=True)
class Limits:
    """Şüphe sınırları. Hız, okunuş yazısındaki harf sayısının süreye oranıdır.

    Konuşmacının yeterince parçası varsa sınırlar onun olağan hızına göre daralır:
    olağan hızın min_share katından yavaş, max_share katından hızlı yazı şüphelidir.
    """

    min_letters_per_sec: float = 5.0
    max_letters_per_sec: float = 22.0
    min_share: float = 0.6
    max_share: float = 1.6


@dataclass(frozen=True)
class Check:
    """Bir parçanın denetimi. reasons boşsa sorun görülmemiştir.

    decision kullanıcının kontrol.tsv dosyasına yazdığı karardır: "tut", "at" ya da boş.
    """

    id: str
    duration: float
    text: str
    letters_per_sec: float
    reasons: tuple[str, ...] = ()
    decision: str = ""

    @property
    def usable(self) -> bool:
        if self.decision:
            return self.decision == KEEP
        return not self.reasons


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", lower_tr(text))


def _repeat(words: list[str]) -> tuple[str, int] | None:
    """Art arda yinelenen sözcük öbeğini ve kaç kez geçtiğini verir."""
    for size in range(1, len(words) // 2 + 1):
        # "çok çok çok" ya da "adım adım" olağandır, uzun öbek iki kez bile olağan değildir
        needed = 5 if size == 1 else 3 if size <= 4 else 2
        run = 0
        for i in range(size, len(words)):
            run = run + 1 if words[i] == words[i - size] else 0
            if run >= size * (needed - 1):
                start = i - run - size + 1
                end = i + 1
                while end < len(words) and words[end] == words[end - size]:
                    end += 1
                return " ".join(words[start : start + size]), (end - start) // size
    return None


def _foreign_letter(text: str) -> str | None:
    for ch in text:
        if ch.isalpha() and "LATIN" not in unicodedata.name(ch, "LATIN"):
            return ch
    return None


def _shorten(text: str, limit: int = 40) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _number(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def check_text(
    text: str,
    duration: float,
    normalized: str = "",
    limits: Limits | None = None,
    from_model: bool = True,
) -> tuple[str, ...]:
    """Yazının sese uymadığını düşündüren nedenler, sorun yoksa boş.

    normalized verilmezse text'ten üretilir; hız bununla ölçülür, "1923" uzun okunur.
    from_model False ise, uydurma kalıp aranmaz: kullanıcı o cümleyi gerçekten yazmıştır.
    """
    if duration <= 0:
        raise ValueError(f"süre {duration} olamaz, saniye olarak sıfırdan büyük olmalı.")
    if not text.strip():
        return ("yazı yok",)
    limits = limits or Limits()
    reasons = []
    repeated = _repeat(_words(text))
    stutter = _STUTTER.search(lower_tr(text))
    if repeated:
        reasons.append(f'"{_shorten(repeated[0])}" art arda {repeated[1]} kez yazılmış')
    elif stutter:
        reasons.append(f'"{stutter[1]}" hecesi art arda yinelenmiş')
    filler = _FILLER.search(lower_tr(text)) if from_model else None
    if filler:
        reasons.append(f'modelin uydurduğu bir kalıp olabilir: "{_shorten(filler[0])}"')
    tag = _SOUND_TAG.search(text)
    if tag:
        reasons.append(f'konuşma yerine ses açıklaması olabilir: "{_shorten(tag[0])}"')
    letter = _foreign_letter(text)
    if letter:
        reasons.append(f'Latin alfabesi dışında harf var: "{letter}"')
    rate = _rate(normalized or normalize_text(text), duration)
    if rate > limits.max_letters_per_sec:
        reasons.append(
            f"yazı sese göre uzun, saniyede {_number(rate)} harf "
            f"(sınır {_number(limits.max_letters_per_sec)})"
        )
    slowest = limits.min_letters_per_sec / (2 if duration < _SHORT_SEC else 1)
    if rate < slowest:
        reasons.append(
            f"yazı sese göre kısa, saniyede {_number(rate)} harf (sınır {_number(slowest)})"
        )
    return tuple(reasons)


def _rate(normalized: str, duration: float) -> float:
    return round(sum(ch.isalpha() for ch in normalized) / duration, 2)


def _speaker_limits(records: list[Record], limits: Limits) -> dict[str, Limits]:
    """Yavaş anlatan ile hızlı konuşanı kendi olağan hızına göre değerlendirir."""
    rates: dict[str, list[float]] = {}
    for r in records:
        found = rates.setdefault(r.speaker, [])
        if r.text and not check_text(r.text, r.duration, r.normalized, limits):
            found.append(_rate(r.normalized or normalize_text(r.text), r.duration))
    result = {}
    for speaker, found in rates.items():
        result[speaker] = limits
        if len(found) >= _ENOUGH:
            usual = median(found)
            result[speaker] = replace(
                limits,
                min_letters_per_sec=max(limits.min_letters_per_sec, usual * limits.min_share),
                max_letters_per_sec=min(limits.max_letters_per_sec, usual * limits.max_share),
            )
    return result


def check_records(
    records: Iterable[Record], limits: Limits | None = None
) -> list[Check]:
    """Kayıt defterindeki her parçayı denetler, sıra değişmez."""
    records = list(records)
    limits = limits or Limits()
    by_speaker = _speaker_limits(records, limits)
    return [
        Check(
            id=r.id,
            duration=r.duration,
            text=r.text,
            letters_per_sec=_rate(r.normalized or normalize_text(r.text), r.duration),
            reasons=check_text(
                r.text, r.duration, r.normalized, by_speaker[r.speaker], r.text_source != "user"
            ),
        )
        for r in records
    ]


def read_decisions(folder: str | Path) -> dict[str, tuple[str, str]]:
    """kontrol.tsv dosyasındaki kararlar: id → (karar, kararın verildiği yazı)."""
    path = Path(folder) / REVIEW_NAME
    if not path.is_file():
        return {}
    try:
        with path.open(encoding="utf-8-sig", newline="") as lines:
            rows = list(csv.DictReader(lines, delimiter="\t", quoting=csv.QUOTE_NONE))
    except UnicodeDecodeError:
        raise ValueError(
            f"{path.name}: UTF-8 değil, kararlar okunamadı. Dosyayı düzenleyicide UTF-8 "
            "olarak kaydedin."
        ) from None
    decisions = {}
    for number, row in enumerate(rows, 2):
        if None in row.values() or None in row or not set(_COLUMNS) <= set(row):
            raise ValueError(
                f"{path.name}, {number}. satır: sütunlar eksik ya da fazla. Sütunlar sekmeyle "
                f"ayrılır: {', '.join(_COLUMNS)}. Yalnız karar sütununu değiştirin."
            )
        decision = lower_tr(row["karar"].strip())
        if decision not in ("", KEEP, DROP):
            raise ValueError(
                f'{path.name}, {number}. satır: karar "{row["karar"]}" anlaşılmadı. '
                f'Parça kullanılacaksa "{KEEP}", kullanılmayacaksa "{DROP}" yazın ya da '
                "boş bırakın."
            )
        if decision:
            decisions[row["id"]] = (decision, row["yazi"])
    return decisions


def _decide(checks: list[Check], decisions: Mapping[str, tuple[str, str]]) -> list[Check]:
    # yazı değiştiyse eski karar başka bir yazı içindir
    return [
        replace(c, decision=decisions[c.id][0])
        if c.id in decisions and decisions[c.id][1] == c.text
        else c
        for c in checks
    ]


def check_folder(
    folder: str | Path, records: Iterable[Record], limits: Limits | None = None
) -> list[Check]:
    """Parçaları denetler, kontrol.tsv dosyasındaki kararları ekler. Dosya yazmaz."""
    return _decide(check_records(records, limits), read_decisions(folder))


def review(
    folder: str | Path, records: Iterable[Record], limits: Limits | None = None
) -> list[Check]:
    """Parçaları denetler, şüphelileri kontrol.tsv dosyasına yazar.

    Kullanıcı karar sütununa "tut" ya da "at" yazar. Yeniden çalışınca, yazısı değişmeyen
    parçaların kararı korunur.
    """
    folder = Path(folder)
    checks = check_folder(folder, records, limits)
    listed = [c for c in checks if c.reasons or c.decision]
    target = folder / REVIEW_NAME
    partial = folder / (REVIEW_NAME + ".yarim")
    with partial.open("w", encoding="utf-8", newline="\n") as out:
        out.write("\t".join(_COLUMNS) + "\n")
        for c in listed:
            row = (c.id, c.decision, "; ".join(c.reasons), _number(c.duration), c.text)
            out.write("\t".join(row) + "\n")
    os.replace(partial, target)
    return checks
