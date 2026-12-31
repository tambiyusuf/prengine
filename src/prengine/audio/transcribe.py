"""Sesi yerel bir konuşma tanıma modeliyle yazıya döker. Ses bilgisayardan çıkmaz.

Kurulum: pip install "prengine[stt]". Modeli kullanıcı seçip indirir, yolunu verir;
sherpa-onnx biçimindeki her Whisper boyu çalışır.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np

from prengine.audio.standardize import Audio

Transcriber = Callable[[Audio], str]

MODEL_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models"
_MAX_SEC = 30.0
_MODEL_RATE = 16000
_ARCHIVES = (".bz2", ".gz", ".xz", ".tar", ".tbz", ".tgz", ".zip")
_ADVICE = (
    "prengine sherpa-onnx biçimini çalıştırır; aynı boyun sherpa-onnx-whisper-... arşivini "
    f"indirip açın ve klasörünü verin: {MODEL_URL}"
)


def _other_format(path: Path) -> str | None:
    """Dosya ya da klasör bilinen başka bir model biçimiyse adını söyler."""
    names = [path.name] if path.is_file() else [p.name for p in path.iterdir()]
    names = [name.lower() for name in names]
    if any(name.endswith(".gguf") or name.startswith("ggml") for name in names):
        return "whisper.cpp modeli (ggml/gguf)"
    if "model.bin" in names:
        return "faster-whisper modeli (CTranslate2)"
    if any(n.endswith(".safetensors") or n.startswith("pytorch_model") for n in names):
        return "Hugging Face Transformers modeli"
    if any(name.endswith((".pt", ".pth")) for name in names):
        return "PyTorch modeli (.pt)"
    return None


def _model_files(path: Path) -> dict[str, str]:
    """Verilen yoldaki modelin parçalarını bulur; bulamazsa nedenini söyler."""
    if not path.exists():
        raise FileNotFoundError(
            f"{path.name}: model bulunamadı. Arşivi açtığınız klasörü verin; "
            f"modeller: {MODEL_URL}"
        )
    chosen = None
    folder = path
    if path.is_file():
        if path.suffix.lower() in _ARCHIVES:
            raise ValueError(
                f"{path.name}: bu sıkıştırılmış bir arşiv. Önce açın (tar xf {path.name}), "
                "sonra çıkan klasörü verin."
            )
        if path.suffix.lower() != ".onnx":
            found = _other_format(path) or "tanınmayan bir dosya"
            raise ValueError(f"{path.name}: bu {found}. {_ADVICE}")
        folder = path.parent
        chosen = path.name

    encoders = sorted(folder.glob("*encoder*.onnx"))
    if not encoders:
        # arşiv kendi adıyla bir klasör daha açar
        inner = sorted({p.parent for p in folder.glob("*/*encoder*.onnx")})
        if len(inner) == 1:
            folder = inner[0]
            encoders = sorted(folder.glob("*encoder*.onnx"))
        elif inner:
            names = ", ".join(p.name for p in inner)
            raise ValueError(
                f"{folder.name}: içinde birden çok model klasörü var ({names}). "
                "Kullanmak istediğiniz klasörü verin."
            )
    if not encoders:
        found = _other_format(folder)
        what = f"bu {found}" if found else "içinde encoder dosyası (.onnx) yok"
        raise ValueError(f"{path.name}: {what}. {_ADVICE}")

    prefixes = sorted({p.name.split("encoder")[0] for p in encoders}, key=len, reverse=True)
    if chosen:
        prefixes = [p for p in prefixes if chosen.startswith(p)][:1]
    if len(prefixes) != 1:
        names = ", ".join(p.name for p in encoders)
        raise ValueError(
            f"{folder.name}: klasörde birden çok model var ({names}). Her modeli ayrı klasöre "
            "koyun ya da istediğiniz modelin encoder dosyasını verin."
        )
    prefix = prefixes[0]
    if ".en" in prefix:
        raise ValueError(
            f"{path.name}: bu model yalnız İngilizce bilir (.en). Aynı boyun .en olmayan "
            f"sürümünü indirin: {MODEL_URL}"
        )

    files = {}
    for part in ("encoder", "decoder", "joiner"):
        small, full = folder / f"{prefix}{part}.int8.onnx", folder / f"{prefix}{part}.onnx"
        if small.is_file() or full.is_file():
            files[part] = str(small if small.is_file() else full)
    tokens = folder / f"{prefix}tokens.txt"
    if tokens.is_file():
        files["tokens"] = str(tokens)
    missing = [
        name
        for part, name in (
            ("encoder", "encoder.onnx"),
            ("decoder", "decoder.onnx"),
            ("tokens", "tokens.txt"),
        )
        if part not in files
    ]
    if missing:
        raise ValueError(
            f"{path.name}: modelin {', '.join(prefix + name for name in missing)} dosyası yok. "
            "Arşiv yarım açılmış olabilir, yeniden açın ya da yeniden indirin."
        )
    return files


def _model_samples(audio: Audio) -> np.ndarray:
    """Sesi modelin beklediği 16000 Hz'e çevirir."""
    if audio.sample_rate == _MODEL_RATE:
        return audio.samples
    import av

    frame = av.AudioFrame.from_ndarray(
        np.ascontiguousarray(audio.samples, dtype=np.float32)[None], "fltp", "mono"
    )
    frame.sample_rate = audio.sample_rate
    resampler = av.AudioResampler("fltp", "mono", _MODEL_RATE)
    frames = [*resampler.resample(frame), *resampler.resample(None)]
    return np.concatenate([f.to_ndarray()[0] for f in frames])


def load_transcriber(model_path: str | Path, threads: int = 4) -> Transcriber:
    """Kullanıcının indirdiği modeli yükler, sesi yazıya çeviren bir işlev döner.

    model_path sherpa-onnx biçimindeki modelin klasörüdür: Whisper'ın her boyu (tiny, base,
    small, medium, large, turbo) ya da bir NeMo transducer modeli. Dönen işlev bir Audio alır.
    """
    if threads < 1:
        raise ValueError(f"threads {threads} olamaz, en az 1 işlemci çekirdeği gerekir.")
    files = _model_files(Path(model_path))
    try:
        import sherpa_onnx
    except ImportError as error:
        raise ImportError(
            f"Yazıya dökme çalışamadı, sherpa-onnx paketi yüklenemedi ({error}). "
            'Kurmak için: pip install "prengine[stt]"'
        ) from error

    joiner = files.get("joiner")
    try:
        if joiner:
            recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
                model_type="nemo_transducer", num_threads=threads, **files
            )
        else:
            recognizer = sherpa_onnx.OfflineRecognizer.from_whisper(
                language="tr", task="transcribe", num_threads=threads, **files
            )
    except (RuntimeError, MemoryError):
        # özgün hata tam yolu içerir
        raise ValueError(
            f"{Path(model_path).name}: model dosyaları bulundu ama yüklenemedi. Dosya yarım "
            "inmiş ya da bilgisayarın belleği bu boya yetmiyor olabilir. Arşivi yeniden indirin "
            "ya da daha küçük bir boy deneyin."
        ) from None

    def transcribe(audio: Audio) -> str:
        if audio.duration > _MAX_SEC:
            raise ValueError(
                f"{audio.source or 'ses'}: {audio.duration:.0f} sn sürüyor, model tek "
                f"seferde en çok {_MAX_SEC:.0f} sn alıyor, gerisi yazılmazdı. Önce "
                "`prengine split` ile bölün."
            )
        stream = recognizer.create_stream()
        if not joiner:
            # varsayılan sınır hızlı Türkçe konuşmada yazıyı yarıda kesiyor
            stream.set_option("max_tokens_per_second", "20")
        stream.accept_waveform(_MODEL_RATE, _model_samples(audio))
        recognizer.decode_stream(stream)
        return " ".join(stream.result.text.split())

    return transcribe
