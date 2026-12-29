"""Uzun kaydı sessizlikten bölme. Konuşma aralıkları testte verilir."""

from __future__ import annotations

import numpy as np
import pytest

from prengine.audio import Audio, detect_speech, segment_audio

HIZ = 24000


def _bol(araliklar, saniye, **ayar):
    ses = Audio(np.arange(saniye * HIZ, dtype=np.float32), HIZ, "uzun.wav")
    return segment_audio(ses, detector=lambda _: araliklar, **ayar)


def _sinirlar(parcalar):
    return [(round(p.start, 2), round(p.end, 2)) for p in parcalar]


def test_uzun_sessizlik_yeni_parca_baslatir():
    parcalar = _bol([(1, 5), (8, 12)], 14)
    assert _sinirlar(parcalar) == [(0.85, 5.15), (7.85, 12.15)]
    assert not any(p.reason for p in parcalar)


def test_parca_kaydin_dogru_yerinden_alinir():
    parca = _bol([(1, 5), (8, 12)], 14)[1]
    assert parca.audio.samples[0] == round(7.85 * HIZ)
    assert parca.audio.duration == pytest.approx(parca.duration, abs=0.001)
    assert (parca.audio.sample_rate, parca.audio.source) == (HIZ, "uzun.wav")


def test_kisa_ara_parcayi_bolmez():
    assert _sinirlar(_bol([(1, 3), (3.4, 6)], 7)) == [(0.85, 6.15)]


def test_siniri_asan_en_uzun_sessizlikten_bolunur():
    parcalar = _bol([(0, 5), (5.3, 9), (9.5, 14)], 14)
    assert _sinirlar(parcalar) == [(0, 9.15), (9.35, 14)]


def test_bolerken_kirpinti_birakmaz():
    # en uzun ara 1. saniyede ama oradan bölünce çok kısa parça kalır
    parcalar = _bol([(0, 1), (1.5, 7), (7.3, 13)], 13)
    assert _sinirlar(parcalar) == [(0, 7.15), (7.15, 13)]


def test_kisa_parca_yakin_komsuya_eklenir():
    assert _sinirlar(_bol([(1, 5), (5.8, 6.5)], 8)) == [(0.85, 6.65)]
    assert _sinirlar(_bol([(1, 1.7), (2.5, 6)], 8)) == [(0.85, 6.15)]


def test_uzaktaki_kisa_parca_elenir():
    parcalar = _bol([(1, 5), (9, 9.5)], 12)
    assert parcalar[0].reason == ""
    assert "0,8 sn" in parcalar[1].reason and "en az 2 sn" in parcalar[1].reason


def test_araliksiz_uzun_konusma_elenir():
    parca, sonraki = _bol([(1, 16), (18, 22)], 24)
    assert "15,3 sn" in parca.reason and "en çok 12 sn" in parca.reason
    assert sonraki.reason == ""


def test_cok_kisa_bosluktan_kesilmez():
    parcalar = _bol([(1, 8), (8.1, 15)], 16)
    assert len(parcalar) == 1 and parcalar[0].reason


def test_yalniz_kenar_sessizligi_asarsa_kenar_kisalir():
    parca = _bol([(1, 12.9)], 14)[0]
    assert parca.reason == ""
    assert parca.duration == pytest.approx(12)
    assert parca.start <= 1 and parca.end >= 12.9


def test_rastgele_kayitlarda_sinirlar_korunur():
    rastgele = np.random.default_rng(0)
    for _ in range(300):
        sinir = np.cumsum(rastgele.exponential(1.2, 60))
        araliklar = list(zip(sinir[::2].tolist(), sinir[1::2].tolist()))
        parcalar = _bol(araliklar, int(sinir[-1]) + 1)
        for p in parcalar:
            assert p.reason or 2 <= p.duration <= 12 + 1e-6
        for once, sonra in zip(parcalar, parcalar[1:]):
            assert once.end <= sonra.start + 1e-9
        # hiçbir konuşma kaybolmaz
        for bas, son in araliklar:
            assert any(p.start <= bas + 1e-6 and son <= p.end + 1e-6 for p in parcalar)


def test_konusma_yoksa_uyarir(caplog):
    assert _bol([], 5) == []
    assert "uzun.wav" in caplog.text and "konuşma bulunamadı" in caplog.text


@pytest.mark.parametrize(
    "ayar", [{"min_sec": -1}, {"max_sec": 1}, {"max_sec": float("nan")}, {"min_sec": 12}]
)
def test_gecersiz_sure(ayar):
    with pytest.raises(ValueError, match=r"_sec .* olamaz"):
        _bol([(1, 5)], 6, **ayar)


def _konusma(saniye: float, tohum: int = 0) -> np.ndarray:
    """Saniyede dört hecelik, konuşma gibi inip çıkan ses."""
    zaman = np.arange(round(saniye * HIZ)) / HIZ
    ses = sum(np.sin(2 * np.pi * 140 * k * zaman + k + tohum) / k for k in range(1, 25))
    return 0.05 * ses * (0.3 + 0.7 * np.abs(np.sin(2 * np.pi * 2 * zaman + 0.8)))


def _kayit(gurultu: float) -> Audio:
    """Konuşma 1-4, 5-9 ve 9,5-12. saniyelerde."""
    ses = np.random.default_rng(0).normal(0, gurultu, HIZ * 14)
    for bas, son in ((1, 4), (5, 9), (9.5, 12)):
        ses[round(bas * HIZ) : round(son * HIZ)] += _konusma(son - bas)
    return Audio(ses.astype(np.float32), HIZ, "kayit.wav")


@pytest.mark.parametrize("gurultu", [0, 0.0003, 0.003])
def test_konusma_yeri_gurultuye_gore_bulunur(gurultu):
    araliklar = detect_speech(_kayit(gurultu))
    assert np.array(araliklar) == pytest.approx(np.array([(1, 4), (5, 9), (9.5, 12)]), abs=0.06)


def test_hazir_algilayiciyla_bolme():
    parcalar = segment_audio(_kayit(0.0003))
    assert len(parcalar) == 2 and not any(p.reason for p in parcalar)
    assert parcalar[1].start < 5 and parcalar[1].end > 12


@pytest.mark.parametrize("seviye", [0, 0.0001, 0.05])
def test_sessizlik_ve_duz_gurultu_konusma_sayilmaz(seviye):
    ses = np.random.default_rng(0).normal(0, 1, HIZ * 20).astype(np.float32) * seviye
    assert detect_speech(Audio(ses, HIZ)) == []


def test_tikirti_konusma_sayilmaz():
    kayit = _kayit(0.0003)
    kayit.samples[13 * HIZ : 13 * HIZ + 1200] += 0.2
    assert detect_speech(kayit)[-1][1] == pytest.approx(12, abs=0.06)


def test_bos_ses():
    assert detect_speech(Audio(np.zeros(0, dtype=np.float32), HIZ)) == []
