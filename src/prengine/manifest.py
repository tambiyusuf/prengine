"""Ses parçalarını yazılarıyla eşleyip tek kayıt defterinde toplar.

Yazı, sesin yanındaki aynı adlı .txt dosyasında durur; elle düzeltilebilir. Defter her
seferinde bu dosyalardan yeniden kurulur, ses paketi ya da model gerekmez.
"""

from __future__ import annotations

import json
import os
import wave
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from prengine.text import normalize_text, to_ipa

MANIFEST_NAME = "manifest.jsonl"


@dataclass(frozen=True)
class Record:
    """Bir ses parçası. text boşsa yazısı henüz yoktur.

    id ve audio verilen klasöre göredir, yerel yol taşımaz. text_source yazıyı kimin
    verdiğini söyler: "user" ya da "model".
    """

    id: str
    audio: str
    duration: float
    speaker: str
    text: str = ""
    normalized: str = ""
    ipa: str = ""
    text_source: str = ""


def find_audio(folder: str | Path) -> list[Path]:
    """Klasördeki WAV dosyaları, ada göre sıralı."""
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(
            f"{folder.name}: klasör bulunamadı. Ses parçalarının olduğu klasörü verin."
        )
    files = sorted(p for p in folder.rglob("*") if p.suffix.lower() == ".wav" and p.is_file())
    if not files:
        raise ValueError(
            f"{folder.name}: klasörde WAV dosyası yok. Önce kaydı `prengine split` ile "
            "bölün ya da kayıtlarınızı `prengine standardize` ile WAV'a çevirin."
        )
    seen: dict[Path, Path] = {}
    for path in files:
        other = seen.setdefault(path.with_suffix(""), path)
        if other != path:
            raise ValueError(
                f"{path.name} ve {other.name}: aynı .txt dosyasını paylaşıyorlar, yazının "
                "hangisine ait olduğu belli olmaz. Birinin adını değiştirin."
            )
    return files


def text_path(audio: Path) -> Path:
    return audio.with_suffix(".txt")


def read_text(audio: Path) -> str:
    """Sesin yanındaki yazıyı tek satır olarak verir, yoksa boş döner."""
    path = text_path(audio)
    if not path.is_file():
        return ""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(
            f"{path.name}: yazı UTF-8 değil, {error.start}. baytta okunamadı. Türkçe harfler "
            "bozulmasın diye tahmin edilmez; dosyayı düzenleyicide UTF-8 olarak kaydedin."
        ) from None
    return " ".join(text.split())


def _duration(path: Path) -> float:
    try:
        with wave.open(str(path), "rb") as f:
            seconds = f.getnframes() / f.getframerate()
    except (wave.Error, EOFError, ZeroDivisionError):
        raise ValueError(
            f"{path.name}: WAV olarak okunamadı, dosya bozuk ya da sıkıştırılmış bir biçimde. "
            "`prengine standardize` ile yeniden yazdırın."
        ) from None
    if seconds == 0:
        raise ValueError(f"{path.name}: ses boş (0 saniye). Dosyayı silin ya da yeniden alın.")
    return round(seconds, 3)


def read_manifest(folder: str | Path) -> list[Record]:
    """Klasördeki kayıt defterini okur."""
    path = Path(folder) / MANIFEST_NAME
    if not path.is_file():
        raise FileNotFoundError(
            f"{path.name}: klasörde kayıt defteri yok. Önce `prengine manifest` çalıştırın."
        )
    known = {f.name for f in fields(Record)}
    records = []
    with path.open(encoding="utf-8") as lines:
        for number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                data = json.loads(line)
                records.append(Record(**{k: v for k, v in data.items() if k in known}))
            except (ValueError, TypeError, AttributeError):
                raise ValueError(
                    f"{path.name}, {number}. satır: kayıt okunamadı, satır yarım ya da elle "
                    "bozulmuş. Dosyayı silip `prengine manifest` ile yeniden kurun; "
                    "yazılar .txt dosyalarında durduğu için kaybolmaz."
                ) from None
    return records


def _from_model(folder: Path) -> dict[str, str]:
    """Önceki defterde modelin yazdığı metinler."""
    try:
        return {r.id: r.text for r in read_manifest(folder) if r.text_source == "model"}
    except (FileNotFoundError, ValueError):
        return {}


def build_manifest(
    folder: str | Path,
    custom_dict: Mapping[str, str] | None = None,
    model_texts: Mapping[str, str] | None = None,
) -> list[Record]:
    """Klasördeki sesleri ve yazıları okur, manifest.jsonl dosyasını yeniden kurar.

    Alt klasör varsa ilk klasörün adı konuşmacıdır. model_texts bu çalıştırmada modelin
    yazdığı metinlerdir (id: metin); elle değiştirilen yazı "user" sayılır.
    """
    folder = Path(folder)
    files = find_audio(folder)
    from_model = {**_from_model(folder), **(model_texts or {})}
    records = []
    for path in files:
        relative = path.relative_to(folder)
        key = relative.with_suffix("").as_posix()
        text = read_text(path)
        source = "model" if from_model.get(key) == text else "user"
        records.append(
            Record(
                id=key,
                audio=relative.as_posix(),
                duration=_duration(path),
                speaker=relative.parts[0] if len(relative.parts) > 1 else "speaker_0",
                text=text,
                normalized=normalize_text(text, custom_dict=custom_dict) if text else "",
                ipa=to_ipa(text, custom_dict=custom_dict) if text else "",
                text_source=source if text else "",
            )
        )

    # yarıda kesilirse eski defter sağlam kalır
    target = folder / MANIFEST_NAME
    partial = folder / (MANIFEST_NAME + ".yarim")
    with partial.open("w", encoding="utf-8", newline="\n") as out:
        for record in records:
            out.write(json.dumps(asdict(record), ensure_ascii=False) + "\n")
    os.replace(partial, target)
    return records
