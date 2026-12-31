"""Parçaları seçilen modelin eğitim kodunun okuduğu biçimde yeni bir klasöre yazar.

Kaynak klasör değişmez. Şüpheli ve "at" denen parçalar alınmaz.
"""

from __future__ import annotations

import json
import random
import re
import shutil
import warnings
import wave
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from prengine.manifest import build_manifest
from prengine.profiles import Profile, get_profile, prepare
from prengine.quality import DROP, Limits, check_folder

VALIDATION_SHARE = 0.05

_PART_NUMBER = re.compile(r"_\d+$")


@dataclass(frozen=True)
class Item:
    """Yeni klasöre yazılan bir parça. audio, çıktı klasörüne göredir."""

    id: str
    audio: str
    duration: float
    speaker: str
    text: str
    normalized: str
    prepared: str


@dataclass(frozen=True)
class Export:
    """Dışa aktarmanın özeti. skipped, alınmayan parçalar ve nedenleridir."""

    folder: Path
    format: str
    train: tuple[Item, ...]
    validation: tuple[Item, ...]
    skipped: tuple[tuple[str, str], ...] = ()
    speakers: Mapping[str, int] = field(default_factory=dict)

    @property
    def duration(self) -> float:
        return sum(i.duration for i in (*self.train, *self.validation))


def _source(key: str) -> str:
    """kayit_0007 parçasının hangi kayıttan bölündüğü."""
    return _PART_NUMBER.sub("", key)


def split_validation(
    items: Sequence[Item], share: float = VALIDATION_SHARE, seed: int = 0
) -> tuple[list[Item], list[Item]]:
    """Parçaları eğitim ve doğrulama olarak ayırır.

    Aynı kayıttan bölünen parçalar iki tarafa dağılmaz. Kayıtlar bunun için çok büyükse
    bir kaydın yalnız son parçaları ayrılır.
    """
    if len(items) < 2:
        return list(items), []
    wanted = max(1, round(len(items) * share))
    sources: dict[str, list[Item]] = {}
    for item in items:
        sources.setdefault(_source(item.id), []).append(item)
    names = sorted(sources)
    random.Random(seed).shuffle(names)
    chosen: set[str] = set()
    for name in names:
        group = [i.id for i in sources[name]]
        if len(chosen) + len(group) <= wanted:
            chosen.update(group)
    if not chosen:
        largest = max(names, key=lambda n: len(sources[n]))
        chosen.update(i.id for i in sources[largest][-wanted:])
    return (
        [i for i in items if i.id not in chosen],
        [i for i in items if i.id in chosen],
    )


def _write(path: Path, lines: Sequence[str]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as out:
        out.writelines(line + "\n" for line in lines)


def _styletts2(out: Path, train: list[Item], val: list[Item], ids: Mapping[str, int]) -> None:
    for name, items in (("train_list.txt", train), ("val_list.txt", val)):
        _write(out / name, [f"{i.audio}|{i.prepared}|{ids[i.speaker]}" for i in items])


def _piper(out: Path, train: list[Item], val: list[Item], ids: Mapping[str, int]) -> None:
    # doğrulama payını Piper kendisi ayırır
    several = len(ids) > 1
    rows = [
        "|".join([i.audio, *([i.speaker] if several else []), i.prepared])
        for i in (*train, *val)
    ]
    _write(out / "metadata.csv", rows)


def _f5tts(out: Path, train: list[Item], val: list[Item], ids: Mapping[str, int]) -> None:
    # F5-TTS göreli yolu kabul etmez, doğrulama ayrımı da istemez
    rows = [f"{(out / i.audio).as_posix()}|{i.prepared}" for i in (*train, *val)]
    _write(out / "metadata.csv", ["audio_file|text", *rows])


def _coqui(out: Path, train: list[Item], val: list[Item], ids: Mapping[str, int]) -> None:
    for name, items in (("metadata_train.csv", train), ("metadata_eval.csv", val)):
        rows = [f"{i.audio}|{i.prepared}|{i.speaker}" for i in items]
        _write(out / name, ["audio_file|text|speaker_name", *rows])


def _huggingface(
    out: Path, train: list[Item], val: list[Item], ids: Mapping[str, int]
) -> None:
    for name, items in (("train", train), ("validation", val)):
        rows = []
        for i in items:
            target = out / name / i.audio
            target.parent.mkdir(parents=True, exist_ok=True)
            (out / i.audio).replace(target)
            row = {
                "file_name": i.audio,
                "text": i.text,
                "normalized": i.normalized,
                "prepared": i.prepared,
                "speaker": i.speaker,
                "duration": i.duration,
            }
            rows.append(json.dumps(row, ensure_ascii=False))
        if rows:
            _write(out / name / "metadata.jsonl", rows)
    shutil.rmtree(out / "wavs")


_WRITERS: dict[str, Callable[[Path, list[Item], list[Item], Mapping[str, int]], None]] = {
    "styletts2": _styletts2,
    "piper": _piper,
    "f5tts": _f5tts,
    "coqui": _coqui,
    "huggingface": _huggingface,
}


def list_formats() -> tuple[str, ...]:
    return tuple(sorted(_WRITERS))


def _clean(text: str) -> str:
    """Sütun ayıracı ve tırnak, satırları bozar."""
    return " ".join(text.replace("|", " ").replace('"', " ").split())


def _prepare(
    key: str, text: str, profile: Profile, custom_dict: Mapping[str, str] | None
) -> str:
    """prepare ile aynı; uyarı ve hatalar hangi parçadan geldiğini de söyler."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            result = prepare(text, profile, custom_dict=custom_dict)
        except ValueError as error:
            raise ValueError(f"{key}: {error}") from None
    for warning in caught:
        warnings.warn(f"{key}: {warning.message}", warning.category, stacklevel=3)
    return result


def _copy_audio(source: Path, target: Path, sample_rate: int) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(source), "rb") as f:
        same = (f.getframerate(), f.getnchannels(), f.getsampwidth()) == (sample_rate, 1, 2)
    if same:
        shutil.copyfile(source, target)
        return
    # yalnız örnekleme hızı değişecekse ses eki gerekir
    from prengine.audio.standardize import Audio, _read, save_wav

    samples, _ = _read(source, sample_rate)
    save_wav(Audio(samples, sample_rate), target)


def _check_target(folder: Path, out: Path) -> None:
    if out == folder or folder in out.parents:
        raise ValueError(
            f"{out.name}: çıktı klasörü parçaların klasöründe olamaz, sonraki çalıştırmada "
            "çıktılar da parça sayılır. Başka bir yer verin."
        )
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(
            f"{out.name}: bu adda dolu bir klasör ya da dosya var, üzerine yazılmaz. "
            "Yeni bir klasör adı verin."
        )


def export_dataset(
    folder: str | Path,
    out_dir: str | Path,
    profile: str | Profile,
    format: str | None = None,
    custom_dict: Mapping[str, str] | None = None,
    limits: Limits | None = None,
) -> Export:
    """Klasördeki parçalardan modelin eğitim verisini üretir.

    Yazılar .txt dosyalarından yeniden okunur, kayıt defteri güncellenir. format
    verilmezse profilin kendi biçimi kullanılır.
    """
    folder, out = Path(folder).resolve(), Path(out_dir).resolve()
    chosen = get_profile(profile) if isinstance(profile, str) else profile
    kind = format or chosen.export_format
    if kind not in _WRITERS:
        raise ValueError(f"bilinmeyen biçim: {kind!r}; geçerli adlar: {', '.join(list_formats())}")
    _check_target(folder, out)
    records = build_manifest(folder, custom_dict=custom_dict)
    checks = check_folder(folder, records, limits)

    items, skipped = [], []
    for record, check in zip(records, checks, strict=True):
        if not check.usable:
            reason = '"at" denmiş' if check.decision == DROP else "; ".join(check.reasons)
            skipped.append((record.id, reason))
            continue
        if any(ch in record.audio + record.speaker for ch in '|"'):
            raise ValueError(
                f"{record.audio}: adında | ya da tırnak var, veri setinin satırlarını bozar. "
                "Dosyanın ya da klasörün adını değiştirin."
            )
        prepared = _clean(_prepare(record.id, record.text, chosen, custom_dict))
        if not any(ch.isalpha() for ch in prepared):
            skipped.append((record.id, "modele verilecek yazı kalmadı"))
            continue
        items.append(
            Item(
                id=record.id,
                audio=f"wavs/{record.audio}",
                duration=record.duration,
                speaker=record.speaker,
                text=record.text,
                normalized=record.normalized,
                prepared=prepared,
            )
        )
    if not items:
        raise ValueError(
            f"{folder.name}: kullanılabilir parça yok, {len(skipped)} parçanın hepsi elendi. "
            "`prengine check` ile nedenlerine bakın."
        )

    speakers = {name: no for no, name in enumerate(sorted({i.speaker for i in items}))}
    train, val = split_validation(items)
    created = not out.exists()
    out.mkdir(parents=True, exist_ok=True)
    try:
        for item, source in ((i, folder / i.audio.removeprefix("wavs/")) for i in items):
            _copy_audio(source, out / item.audio, chosen.sample_rate)
        _WRITERS[kind](out, train, val, speakers)
        _write_profile(out, chosen, kind, speakers)
    except BaseException:
        # klasör bizden önce boştu, yarım veri seti bırakılmaz
        for path in out.iterdir():
            shutil.rmtree(path) if path.is_dir() else path.unlink()
        if created:
            out.rmdir()
        raise
    return Export(out, kind, tuple(train), tuple(val), tuple(skipped), speakers)


def _write_profile(out: Path, profile: Profile, kind: str, speakers: Mapping[str, int]) -> None:
    """Seslendirirken aynı ayarın kullanılabilmesi için saklanır."""
    from prengine import __version__

    data = {
        "prengine": __version__,
        "profile": profile.name,
        "format": kind,
        "input": profile.input,
        "stress": profile.stress,
        "sample_rate": profile.sample_rate,
        # diğer eğitim kodları numarayı kendisi verir
        "speakers": dict(speakers) if kind == "styletts2" else sorted(speakers),
    }
    (out / "profile.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
