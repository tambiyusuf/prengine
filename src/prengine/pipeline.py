"""Ham kayıtlardan eğitim klasörüne giden bütün adımları sırayla çalıştırır.

Çıktı klasöründe parcalar/ (ses, yazı, kontrol.tsv), profil adıyla veri seti ve rapor.md
olur. Yeniden çalışınca biten kayıtlar atlanır, düzeltilen yazılar ve kararlar kullanılır.
"""

from __future__ import annotations

import errno
import json
import os
import shutil
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import median
from typing import TYPE_CHECKING

from prengine.export import Export, export_dataset
from prengine.manifest import build_manifest, find_audio, read_text, text_path
from prengine.profiles import Profile, get_profile
from prengine.quality import Check, Limits, review

if TYPE_CHECKING:
    from prengine.audio.transcribe import Transcriber

PARTS_NAME = "parcalar"
REPORT_NAME = "rapor.md"
STATE_NAME = "durum.json"

_MEDIA = frozenset(
    ".wav .mp3 .flac .ogg .opus .m4a .aac .wma .aiff .aif .mp4 .mkv .webm .mov".split()
)
_SAMPLE_RATE = 24000
_MIN_SEC = 2.0
_MAX_SEC = 12.0
_COQUI_MAX_SEC = 11.0  # Coqui'nin örnek ayarı 11,6 saniyeden uzununu almıyor
# dışa aktarmanın yazdığı adlar; başka bir şey varsa klasör silinmez
_OURS = frozenset(
    "wavs train validation profile.json metadata.csv metadata_train.csv metadata_eval.csv "
    "train_list.txt val_list.txt".split()
)


@dataclass(frozen=True)
class Recording:
    """İşlenen bir ham kayıt. error doluysa kayıt kullanılamadı."""

    name: str
    size: int = 0
    duration: float = 0.0
    parts: int = 0
    dropped: tuple[tuple[str, float], ...] = ()
    error: str = ""


@dataclass(frozen=True)
class Build:
    """Zincirin özeti. Kullanılabilir parça yoksa export None olur."""

    folder: Path
    recordings: tuple[Recording, ...]
    checks: tuple[Check, ...]
    export: Export | None

    @property
    def untranscribed(self) -> int:
        return sum(not c.text for c in self.checks)

    @property
    def suspicious(self) -> int:
        return sum(bool(c.text) and not c.usable for c in self.checks)


def find_recordings(source: str | Path) -> list[Path]:
    """Dosyanın kendisi ya da klasördeki ses ve video kayıtları, ada göre sıralı."""
    source = Path(source)
    if source.is_file():
        return [source]
    if not source.is_dir():
        raise FileNotFoundError(
            f"{source.name}: kayıt ya da klasör bulunamadı. Adını ve yolunu kontrol edin."
        )
    files = sorted(
        p
        for p in source.rglob("*")
        if p.suffix.lower() in _MEDIA and p.is_file() and not p.name.startswith(".")
    )
    if not files:
        raise ValueError(
            f"{source.name}: klasörde ses ya da video kaydı yok. Aranan uzantılar: "
            f"{', '.join(sorted(_MEDIA))}."
        )
    seen: dict[Path, Path] = {}
    for path in files:
        other = seen.setdefault(path.with_suffix(""), path)
        if other != path:
            raise ValueError(
                f"{path.name} ve {other.name}: uzantısı dışında aynı adı taşıyorlar, parçaları "
                "karışır. Birinin adını değiştirin ya da klasörden çıkarın."
            )
    return files


class _State:
    """Hangi kaydın bittiğini ve modelin yazdığı metinleri tutar."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.settings: dict[str, float] = {}
        self.done: dict[str, Recording] = {}
        self.texts: dict[str, str] = {}
        if not path.is_file():
            return
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.settings = {k: float(data["settings"][k]) for k in ("min_sec", "max_sec")}
            self.texts = dict(data["model_texts"])
            for row in data["recordings"]:
                row["dropped"] = tuple((str(a), float(b)) for a, b in row["dropped"])
                self.done[row["name"]] = Recording(**row)
        except (ValueError, TypeError, KeyError, AttributeError):
            raise ValueError(
                f"{path.name}: önceki çalışmanın kaydı okunamadı, dosya yarım ya da elle "
                "bozulmuş. Yeni bir çıktı klasörü verin."
            ) from None

    def save(self) -> None:
        data = {
            "settings": self.settings,
            "recordings": [asdict(r) for r in self.done.values()],
            "model_texts": self.texts,
        }
        partial = self.path.with_name(self.path.name + ".yarim")
        partial.write_text(
            json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        os.replace(partial, self.path)


def _settings(
    state: _State, profile: Profile, min_sec: float | None, max_sec: float | None
) -> None:
    given = {"min_sec": min_sec, "max_sec": max_sec}
    if state.done:
        for key, value in given.items():
            if value is not None and value != state.settings[key]:
                raise ValueError(
                    f"{key} {value:g} verildi ama bu klasördeki kayıtlar {state.settings[key]:g} "
                    "ile bölünmüş. Aynı değeri kullanın ya da yeni bir çıktı klasörü verin."
                )
        return
    longest = _COQUI_MAX_SEC if profile.export_format == "coqui" else _MAX_SEC
    state.settings = {
        "min_sec": _MIN_SEC if min_sec is None else float(min_sec),
        "max_sec": longest if max_sec is None else float(max_sec),
    }


def _process(
    path: Path,
    name: str,
    parts: Path,
    work: Path,
    state: _State,
    sample_rate: int,
    transcribe: Transcriber | None,
) -> Recording:
    """Kaydı böler, parçaları yazar. Parçalar ancak kayıt bitince yerine taşınır."""
    from prengine.audio import save_wav, segment_audio, segment_by_sentence, standardize_audio

    audio = standardize_audio(path, sample_rate=sample_rate)
    limits = state.settings
    own = read_text(path)
    dropped: list[tuple[str, float]] = []
    pieces: list[tuple[object, str | None]] = []
    if own:
        if audio.duration > limits["max_sec"]:
            raise ValueError(
                f"{path.name}: yanında yazısı var ama kayıt {audio.duration:.0f} sn, sınır "
                f"{limits['max_sec']:g} sn. Yazının hangi bölümü hangi parçaya düşer bilinemez. "
                "Kaydı kısa dosyalara ayırın ya da bölünmesi için .txt dosyasını kaldırın."
            )
        pieces.append((audio, own))
    else:
        if transcribe:
            segments = segment_by_sentence(audio, transcribe, **limits)
        else:
            segments = segment_audio(audio, **limits)
        for s in segments:
            if s.reason:
                dropped.append((s.reason, round(s.duration, 2)))
            else:
                pieces.append((s.audio, s.text if transcribe else None))

    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    relative = Path(name).with_suffix("")
    target = parts / relative.parent
    target.mkdir(parents=True, exist_ok=True)
    texts = {}
    for number, (piece, text) in enumerate(pieces, 1):
        stem = f"{relative.name}_{number:04d}"
        save_wav(piece, work / f"{stem}.wav")
        if text is not None:
            (work / f"{stem}.txt").write_text(text + "\n", encoding="utf-8")
            if not own:
                texts[(relative.parent / stem).as_posix()] = text
    for file in sorted(work.iterdir()):
        os.replace(file, target / file.name)
    work.rmdir()
    state.texts.update(texts)
    return Recording(
        name=name,
        size=path.stat().st_size,
        duration=round(audio.duration, 2),
        parts=len(pieces),
        dropped=tuple(dropped),
    )


def _fill_texts(parts: Path, state: _State, transcribe: Transcriber) -> int:
    """Önceki çalışmada yazısız kalan parçaları yazıya döker."""
    from prengine.audio import standardize_audio

    count = 0
    for path in find_audio(parts):
        if text_path(path).exists():
            continue
        text = " ".join(transcribe(standardize_audio(path, 16000)).split())
        state.texts[path.relative_to(parts).with_suffix("").as_posix()] = text
        # önce durum yazılır, yarıda kesilirse yazı kullanıcınınki sanılmaz
        state.save()
        text_path(path).write_text(text + "\n", encoding="utf-8")
        count += 1
    return count


def _replace_dataset(target: Path, export: Callable[[], Export]) -> Export:
    """Önceki veri setinin yerine yenisini koyar. Hata olursa eskisi geri gelir."""
    old = target.with_name(f".{target.name}.eski")
    if old.exists() and not target.exists():
        old.rename(target)  # önceki çalışma yarıda kesilmiş
    if target.exists():
        names = {p.name for p in target.iterdir()} if target.is_dir() else {target.name}
        if names - _OURS or (names and "profile.json" not in names):
            extra = ", ".join(sorted(names - _OURS)[:3]) or "profile.json yok"
            raise ValueError(
                f"{target.name}: klasörde prengine'in yazmadığı dosyalar var ({extra}), "
                "silinmesin diye yenilenmedi. Onları başka yere taşıyıp yeniden çalıştırın."
            )
        shutil.rmtree(old, ignore_errors=True)
        target.rename(old)
    try:
        result = export()
    except BaseException:
        if old.exists() and not target.exists():
            old.rename(target)
        raise
    shutil.rmtree(old, ignore_errors=True)
    return result


def build_dataset(
    source: str | Path,
    out_dir: str | Path,
    profile: str | Profile,
    transcribe: Transcriber | None = None,
    format: str | None = None,
    custom_dict: Mapping[str, str] | None = None,
    min_sec: float | None = None,
    max_sec: float | None = None,
    limits: Limits | None = None,
    progress: Callable[[str], None] | None = None,
) -> Build:
    """Kayıtları standarda getirir, böler, yazıya döker, denetler ve dışa aktarır.

    source tek kayıt ya da klasördür; alt klasörün adı konuşmacıdır. Yanında aynı adlı .txt
    olan kısa kayıt bölünmez, yazısı kullanılır. transcribe verilmezse yazıları parcalar/
    içine siz eklersiniz. progress her adımda kısa bir Türkçe satırla çağrılır.
    """
    source, out = Path(source).resolve(), Path(out_dir).resolve()
    chosen = get_profile(profile) if isinstance(profile, str) else profile
    say = progress or (lambda line: None)
    files = find_recordings(source)
    if source.is_dir() and (out == source or source in out.parents):
        raise ValueError(
            f"{out.name}: çıktı klasörü kayıtların klasöründe olamaz, sonraki çalıştırmada "
            "parçalar da kayıt sayılır. Başka bir yer verin."
        )
    parts = out / PARTS_NAME
    if out.is_dir() and any(out.iterdir()) and not (out / STATE_NAME).is_file():
        raise ValueError(
            f"{out.name}: klasör dolu ve bu komutla oluşturulmamış. Yeni bir klasör adı verin."
        )
    state = _State(out / STATE_NAME)
    _settings(state, chosen, min_sec, max_sec)
    parts.mkdir(parents=True, exist_ok=True)
    state.save()

    root = source if source.is_dir() else source.parent
    recordings = []
    for number, path in enumerate(files, 1):
        name = path.relative_to(root).as_posix()
        place = f"[{number}/{len(files)}] {name}"
        known = state.done.get(name)
        if known:
            if known.size != path.stat().st_size:
                say(
                    f"{place}: kayıt değişmiş ama eski parçaları kullanıldı; yenisi için "
                    "başka bir çıktı klasörü verin"
                )
            else:
                say(f"{place}: daha önce bölünmüş, atlandı")
            recordings.append(known)
            continue
        say(f"{place}: işleniyor")
        rate = max(_SAMPLE_RATE, chosen.sample_rate)
        try:
            done = _process(path, name, parts, out / ".yarim", state, rate, transcribe)
        except (ValueError, OSError) as error:
            if isinstance(error, OSError) and error.errno in (errno.ENOSPC, errno.EROFS):
                raise
            reason = str(error)
            if isinstance(error, OSError) and error.errno:
                reason = f"{path.name}: okunamadı ya da parçaları yazılamadı ({error.strerror})"
            say(f"{place}: alınamadı. {reason}")
            recordings.append(Recording(name, error=reason))
            continue
        state.done[name] = done
        state.save()
        recordings.append(done)
        say(f"{place}: {done.parts} parça")

    try:
        find_audio(parts)
    except ValueError:
        # hiçbir kayıttan parça çıkmadı
        result = Build(out, tuple(recordings), (), None)
        _write_report(result, chosen)
        return result
    if transcribe:
        filled = _fill_texts(parts, state, transcribe)
        if filled:
            say(f"{filled} yazısız parça yazıya döküldü")
    records = build_manifest(parts, custom_dict=custom_dict, model_texts=state.texts)
    checks = review(parts, records, limits)
    exported = None
    if any(c.usable for c in checks):
        target = out / chosen.name
        exported = _replace_dataset(
            target,
            lambda: export_dataset(parts, target, chosen, format, custom_dict, limits),
        )
    result = Build(out, tuple(recordings), tuple(checks), exported)
    _write_report(result, chosen)
    return result


def _time(seconds: float) -> str:
    minutes, rest = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours} sa {minutes} dk"
    return f"{minutes} dk {rest} sn" if minutes else f"{rest} sn"


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _write_report(build: Build, profile: Profile) -> None:
    checks, exported = build.checks, build.export
    usable = [c for c in checks if c.usable]
    lines = ["# Veri seti raporu", "", f"Profil: {profile.name}", ""]
    lines += ["| | Parça | Süre |", "|---|---:|---:|"]
    lines.append(
        f"| Ham kayıt | {len(build.recordings)} kayıt | "
        f"{_time(sum(r.duration for r in build.recordings))} |"
    )
    lines.append(f"| Bölünen | {len(checks)} | {_time(sum(c.duration for c in checks))} |")
    if exported:
        for title, items in (("Eğitim", exported.train), ("Doğrulama", exported.validation)):
            lines.append(f"| {title} | {len(items)} | {_time(sum(i.duration for i in items))} |")
        lengths = [i.duration for i in (*exported.train, *exported.validation)]
        low, middle, high = (
            f"{v:.1f}".replace(".", ",") for v in (min(lengths), median(lengths), max(lengths))
        )
        lines += ["", f"Parça süresi: en kısa {low}, ortanca {middle}, en uzun {high} sn."]
        lines += ["", "## Konuşmacılar", "", "| Ad | Parça | Süre |", "|---|---:|---:|"]
        for speaker in sorted(exported.speakers):
            every = (*exported.train, *exported.validation)
            own = [i.duration for i in every if i.speaker == speaker]
            lines.append(f"| {_cell(speaker)} | {len(own)} | {_time(sum(own))} |")
    else:
        lines += ["", "Kullanılabilir parça olmadığı için veri seti yazılmadı."]

    lines += ["", "## Kayıtlar", "", "| Kayıt | Süre | Parça | Bölerken elenen |"]
    lines.append("|---|---:|---:|---:|")
    for r in build.recordings:
        if r.error:
            lines.append(f"| {_cell(r.name)} | - | alınamadı | - |")
        else:
            lost = _time(sum(seconds for _, seconds in r.dropped)) if r.dropped else "-"
            lines.append(f"| {_cell(r.name)} | {_time(r.duration)} | {r.parts} | {lost} |")
    errors = [r.error for r in build.recordings if r.error]
    if errors:
        lines += ["", "Alınamayan kayıtlar:", "", *(f"- {e}" for e in errors)]

    if exported:
        skipped = exported.skipped
    else:
        skipped = tuple((c.id, "; ".join(c.reasons) or '"at" denmiş') for c in checks)
    if skipped:
        lines += ["", f"## Alınmayan parçalar ({len(skipped)})", ""]
        lines += [f"- `{key}`: {reason}" for key, reason in skipped]
    if len(usable) < len(checks):
        lines += [
            "",
            f"Yazıyı `{PARTS_NAME}/` içindeki .txt dosyasında düzeltin ya da "
            f"`{PARTS_NAME}/kontrol.tsv` dosyasında karar verin, sonra aynı komutu yeniden "
            "çalıştırın.",
        ]
    (build.folder / REPORT_NAME).write_text("\n".join(lines) + "\n", encoding="utf-8")
