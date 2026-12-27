import csv
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
VERI = KOK / "olcum" / "veri"
UNLULER = set("aeıioöuüâîû")


def kucult(metin: str) -> str:
    return metin.replace("I", "ı").replace("İ", "i").lower()


def hece_sayisi(yazim: str) -> int:
    return sum(1 for h in kucult(yazim) if h in UNLULER)


def oku(ad: str) -> list[dict[str, str]]:
    with open(VERI / ad, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def test_normalizasyon_verisi():
    satirlar = oku("normalizasyon.tsv")
    assert satirlar, "normalizasyon.tsv boş"
    gorulen: set[str] = set()
    for satir in satirlar:
        for alan, deger in satir.items():
            assert deger.strip(), f"boş alan: {alan!r} satır={satir}"
        girdi = satir["girdi"]
        assert girdi not in gorulen, f"tekrar eden girdi: {girdi!r}"
        gorulen.add(girdi)


def test_okunus_verisi():
    satirlar = oku("okunus.tsv")
    assert satirlar, "okunus.tsv boş"
    gorulen: set[str] = set()
    for satir in satirlar:
        for alan, deger in satir.items():
            assert deger.strip(), f"boş alan: {alan!r} satır={satir}"
        yazim = satir["yazım"]
        assert yazim not in gorulen, f"tekrar eden yazım: {yazim!r}"
        gorulen.add(yazim)
        vurgu = satir["vurgu_sondan"]
        if vurgu == "-":
            continue
        assert vurgu.isdigit() and int(vurgu) > 0, f"geçersiz vurgu_sondan: {vurgu!r}"
        assert int(vurgu) <= hece_sayisi(yazim), (
            f"vurgu_sondan hece sayısını aşıyor: {yazim!r} vurgu={vurgu} "
            f"hece={hece_sayisi(yazim)}"
        )
