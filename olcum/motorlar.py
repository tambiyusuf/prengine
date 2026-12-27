"""Ölçülecek motorlar. Her motor iki işlev verir: normallestir ve fonemle."""

from prengine.text import normalize_text, to_ipa


class Yerel:
    def normallestir(self, metin):
        return normalize_text(metin)

    def fonemle(self, metin):
        return to_ipa(metin)


class Espeak:
    # normalizasyonu ayrı vermiyor, o yüzden sadece okunuşu ölçüyoruz
    normallestir = None

    def __init__(self):
        import espeakng_loader
        from phonemizer.backend import EspeakBackend
        from phonemizer.backend.espeak.wrapper import EspeakWrapper

        EspeakWrapper.set_library(espeakng_loader.get_library_path())
        EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
        self._arka = EspeakBackend("tr", with_stress=True)

    def fonemle(self, metin):
        # espeak kapalı hecedeki ü sesini ø yazıyor, ö için œ kullanıyor
        return self._arka.phonemize([metin], strip=True)[0].replace("ø", "y")


MOTORLAR = {"espeak": Espeak, "yerel": Yerel}
