"""Cümle sonundan bölme. Model yerine testte yazılmış sahte dökücü kullanılır."""

from __future__ import annotations

import numpy as np

from prengine.audio import Audio, segment_by_sentence

HIZ = 16000


class _Konusma:
    """Her cümle, aralarında duraksama olan öbeklerden oluşur; öbek: (yazı, sonraki boşluk)."""

    def __init__(self, *obekler):
        self.sozcukler = []
        self.araliklar = []
        self.sureler = []
        zaman = 0.5
        for yazi, bosluk in obekler:
            bas = zaman
            for sozcuk in yazi.split():
                sure = 0.07 * len(sozcuk)
                self.sozcukler.append((zaman + sure / 2, sozcuk))
                zaman += sure
            self.araliklar.append((bas, zaman))
            zaman += bosluk
        self.ses = Audio(np.arange(round((zaman + 0.5) * HIZ), dtype=np.float64), HIZ, "k.wav")

    def dok(self, ses):
        self.sureler.append(ses.duration)
        bas = ses.samples[0] / HIZ
        son = bas + ses.duration
        return " ".join(s for z, s in self.sozcukler if bas <= z <= son)

    def bol(self, **ayar):
        return segment_by_sentence(
            self.ses, self.dok, detector=lambda _: self.araliklar, **ayar
        )


UC_CUMLE = (
    ("Akşam eve dönerken", 0.5),
    ("yolda eski arkadaşımı gördüm.", 0.3),
    ("Bana uzun uzun", 0.55),
    ("yeni işini ve taşındığı şehri anlattı.", 0.3),
    ("Sonra birlikte çay içmeye gittik.", 0.4),
)


def test_cumle_sonundan_boler():
    # en uzun duraksamalar cümle ortasında, yine de cümle sonu bulunur
    parcalar = _Konusma(*UC_CUMLE).bol()
    assert [p.text for p in parcalar] == [
        "Akşam eve dönerken yolda eski arkadaşımı gördüm.",
        "Bana uzun uzun yeni işini ve taşındığı şehri anlattı.",
        "Sonra birlikte çay içmeye gittik.",
    ]
    assert all(p.sentence and not p.reason for p in parcalar)


def test_kisa_cumleler_birlesir():
    konusma = _Konusma(("Evet.", 0.4), ("Bunu ben de düşünmüştüm açıkçası.", 0.4), ("Olur.", 0.1))
    (parca,) = konusma.bol()
    assert parca.text == "Evet. Bunu ben de düşünmüştüm açıkçası. Olur."
    assert parca.sentence


def test_uzun_cumle_sessizlikten_bolunur():
    obekler = [("bu cümle bitmek bilmeyen uzun bir anlatımla sürüp gidiyor", 0.3)] * 4
    konusma = _Konusma(*obekler, ("ve sonunda bitiyor.", 0.1))
    parcalar = konusma.bol()
    assert len(parcalar) > 1
    assert all(p.duration <= 12 and not p.sentence for p in parcalar)


def test_uzun_kayitta_hicbir_sozcuk_kaybolmaz():
    konusma = _Konusma(*UC_CUMLE * 12)
    parcalar = konusma.bol()
    assert " ".join(p.text for p in parcalar) == " ".join(s for _, s in konusma.sozcukler)
    assert all(p.sentence for p in parcalar)
    assert max(konusma.sureler) <= 28


def test_model_pencereyi_yarida_birakirsa_kisa_pencere_denenir():
    konusma = _Konusma(*UC_CUMLE * 4)
    tam = konusma.dok
    konusma.dok = lambda ses: tam(ses) if ses.duration < 16 else "Akşam."
    parcalar = konusma.bol()
    assert sum(p.sentence for p in parcalar) >= 11


def test_yazisi_tutmayan_parca_cumle_sayilmaz():
    konusma = _Konusma(*UC_CUMLE)
    tam = konusma.dok
    konusma.dok = lambda ses: tam(ses) if ses.duration > 8 else "Bambaşka bir yazı."
    assert not any(p.sentence for p in konusma.bol())


def test_araliksiz_uzun_konusma_modele_verilmez():
    konusma = _Konusma(("aralıksız " * 60, 0.1))
    (parca,) = konusma.bol()
    assert "ara vermeden" in parca.reason and parca.text == ""
    assert konusma.sureler == []


def test_konusma_yoksa_bos_doner(caplog):
    ses = Audio(np.zeros(HIZ, dtype=np.float32), HIZ, "sessiz.wav")
    assert segment_by_sentence(ses, lambda _: "") == []
    assert "sessiz.wav" in caplog.text
