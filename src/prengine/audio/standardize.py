"""Kayıtları tek biçime getirir: tek kanal, aynı örnekleme hızı, aynı ses seviyesi."""

from __future__ import annotations

import logging
import math
import wave
from dataclasses import dataclass
from pathlib import Path

import av
import numpy as np

from prengine.audio.loudness import measure_loudness

_log = logging.getLogger(__name__)

_LIMIT_BLOCK_SEC = 0.005
# kanallar birbirini bundan çok söndürüyorsa ters fazdadır
_CANCELLED = 0.01


@dataclass(frozen=True, eq=False)
class Audio:
    """Tek kanallı ses. source yalnız dosya adıdır, yerel yol taşımaz."""

    samples: np.ndarray
    sample_rate: int
    source: str = ""

    @property
    def duration(self) -> float:
        return len(self.samples) / self.sample_rate


def _peak(samples: np.ndarray) -> float:
    return float(max(samples.max(), -samples.min()))


def _decode(
    path: Path, sample_rate: int, channel: int | None
) -> tuple[np.ndarray, int, bool]:
    """Sesi okur; örnekleri, kaynağın hızını ve kanalların sönüp sönmediğini verir."""
    buffer = bytearray()  # uzun kayıtta parçaları ayrıca birleştirmek belleği ikiye katlar
    source_rate = 0
    broken = 0
    mixed = strongest = 0.0

    def collect(frames: list) -> None:
        nonlocal mixed, strongest
        for frame in frames:
            channels = frame.to_ndarray()
            mono = channels.mean(axis=0) if channel is None else channels[channel]
            mixed += float(np.dot(mono, mono))
            strongest += float(np.max(np.einsum("ij,ij->i", channels, channels)))
            buffer.extend(mono.astype(np.float32).tobytes())

    with av.open(str(path)) as container:
        if not container.streams.audio:
            raise ValueError(
                f"{path.name}: dosya açıldı ama içinde ses kanalı yok "
                "(sessiz video ya da resim olabilir). Ses içeren bir dosya verin."
            )
        stream = container.streams.audio[0]
        resampler = None
        shape = None
        for packet in container.demux(stream):
            try:
                frames = packet.decode()
            except av.error.FFmpegError:
                broken += 1
                continue
            for frame in frames:
                current = (frame.format.name, frame.layout.name, frame.sample_rate)
                if current != shape:
                    # hız ya da kanal sayısı kayıt ortasında değişebilir
                    if resampler is not None:
                        collect(resampler.resample(None))
                    resampler = av.AudioResampler("fltp", frame.layout, sample_rate)
                    shape = current
                    source_rate = source_rate or frame.sample_rate
                frame.pts = None
                collect(resampler.resample(frame))
        if resampler is not None:
            collect(resampler.resample(None))

    if not buffer:
        raise ValueError(
            f"{path.name}: ses kanalı var ama tek bir örnek bile çözülemedi "
            f"({broken} bozuk parça). Kayıt boş ya da bozuk, kaynağından yeniden alın."
        )
    if broken:
        _log.warning(
            "%s: %d parça bozuk olduğu için çözülemedi ve atlandı, kayıt o yerlerde kısalır. "
            "Sonucu dinleyin, gerekirse dosyayı kaynağından yeniden alın.",
            path.name,
            broken,
        )
    samples = np.frombuffer(buffer, dtype=np.float32)
    return samples, source_rate, mixed < strongest * _CANCELLED


def _open_error(path: Path, error: av.error.FFmpegError) -> str:
    """FFmpeg hatasını nedeni ve çözümüyle anlatır. Özgün metin tam yolu içerir, alınmaz."""
    if isinstance(error, PermissionError):
        return f"{path.name}: dosyayı okuma izni yok. Dosya izinlerini düzeltin."
    return (
        f"{path.name}: ses olarak açılamadı, dosya bozuk, yarım inmiş ya da desteklenmeyen "
        f"bir biçimde (FFmpeg: {error.strerror}). Dosyanın bir oynatıcıda çaldığını "
        "doğrulayın, çalıyorsa WAV ya da MP3'e çevirip yeniden deneyin."
    )


def _read(path: Path, sample_rate: int) -> tuple[np.ndarray, int]:
    if path.is_dir():
        raise ValueError(f"{path.name}: bu bir klasör. Tek bir ses dosyası verin.")
    if not path.is_file():
        raise FileNotFoundError(
            f"{path.name}: dosya bulunamadı. Adını, uzantısını ve klasörünü kontrol edin."
        )
    if path.stat().st_size == 0:
        raise ValueError(
            f"{path.name}: dosya boş (0 bayt), kayıt ya da kopyalama yarım kalmış olabilir. "
            "Dosyayı yeniden alın."
        )
    try:
        samples, source_rate, cancelled = _decode(path, sample_rate, None)
        if cancelled:
            _log.warning(
                "%s: sağ ve sol kanal ters fazda, toplanınca ses birbirini söndürüyor. "
                "Yalnız ilk kanal kullanıldı.",
                path.name,
            )
            samples, source_rate, _ = _decode(path, sample_rate, 0)
    except av.error.FFmpegError as error:
        raise ValueError(_open_error(path, error)) from None
    if not math.isfinite(_peak(samples)):
        raise ValueError(
            f"{path.name}: seste sayı olmayan ya da sonsuz örnek var, seviye hesaplanamaz. "
            "Dosyayı 16 bit WAV olarak yeniden dışa aktarın."
        )
    return samples, source_rate


def _limit_peaks(samples: np.ndarray, sample_rate: int, ceiling: float) -> None:
    """Yalnız tavanı aşan yerleri yumuşakça kısar, kaydın gerisine dokunmaz."""
    if _peak(samples) <= ceiling:
        return
    block = max(1, round(sample_rate * _LIMIT_BLOCK_SEC))
    starts = np.arange(0, len(samples), block)
    peaks = np.maximum(
        np.maximum.reduceat(samples, starts), -np.minimum.reduceat(samples, starts)
    )
    gain = ceiling / np.maximum(peaks, ceiling)
    # komşu bloğun kısılması hesaba katılınca geçiş hiçbir yerde tavanı aşmaz
    padded = np.pad(gain, 1, mode="edge")
    gain = np.minimum(np.minimum(padded[:-2], padded[1:-1]), padded[2:])
    centers = starts + block / 2
    padded = np.pad(gain, 1, mode="edge")
    touched = np.minimum(np.minimum(padded[:-2], padded[1:-1]), padded[2:]) < 1
    for start in starts[touched]:
        index = np.arange(start, min(start + block, len(samples)))
        samples[index] *= np.interp(index, centers, gain).astype(np.float32)
    np.clip(samples, -ceiling, ceiling, out=samples)


def standardize_audio(
    path: str | Path,
    sample_rate: int = 24000,
    loudness: float = -23.0,
    peak: float = -1.0,
) -> Audio:
    """Kaydı tek kanala, verilen örnekleme hızına ve ses seviyesine getirir.

    loudness LUFS, peak dBFS cinsindendir. Tamamen sessiz kayıt olduğu gibi döner.
    """
    if sample_rate < 8000:
        raise ValueError(
            f"sample_rate {sample_rate} olamaz, en az 8000 Hz olmalı: daha düşük hızda "
            "konuşma anlaşılmaz. Modelin istediği hızı verin, örneğin 24000."
        )
    if not math.isfinite(loudness) or loudness >= 0:
        raise ValueError(
            f"loudness {loudness} olamaz, 0'dan küçük bir LUFS değeri olmalı: 0 tam "
            "ölçektir. Konuşma için -23 uygundur."
        )
    if not math.isfinite(peak) or peak > 0:
        raise ValueError(
            f"peak {peak} olamaz, en çok 0 dBFS olmalı: üstü WAV dosyasında kırpılır. "
            "Güvenli değer -1."
        )

    path = Path(path)
    samples, source_rate = _read(path, sample_rate)
    if source_rate < sample_rate:
        _log.warning(
            "%s: kaynak %d Hz, istenen %d Hz. Hız yükseltildi ama kayıtta olmayan tiz sesler "
            "geri gelmez. Varsa daha yüksek hızlı özgün kaydı kullanın.",
            path.name,
            source_rate,
            sample_rate,
        )
    # sabit kayma tepe hesabını bozar
    samples -= samples.mean(dtype=np.float64).astype(np.float32)
    current = measure_loudness(samples, sample_rate)
    if math.isinf(current):
        _log.warning(
            "%s: kayıt sessiz ya da çok kısık (-70 LUFS altı), seviye değiştirilmedi. "
            "Mikrofonun açık olduğunu ve doğru dosyayı verdiğinizi kontrol edin.",
            path.name,
        )
    else:
        samples *= np.float32(10 ** ((loudness - current) / 20))
        _limit_peaks(samples, sample_rate, 10 ** (peak / 20))
    return Audio(samples, sample_rate, path.name)


def save_wav(audio: Audio, path: str | Path) -> None:
    """Tek kanallı, 16 bit WAV yazar."""
    scaled = np.clip(np.rint(audio.samples * 32767), -32768, 32767)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(audio.sample_rate)
        f.writeframes(scaled.astype("<i2").tobytes())
