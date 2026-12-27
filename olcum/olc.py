"""Test setini bir motorla çalıştırır, sonucu bir önceki raporla karşılaştırır."""

import argparse
import csv
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from motorlar import MOTORLAR

BURASI = Path(__file__).resolve().parent
RAPORLAR = BURASI.parent / "raporlar"
UNLULER = "aeɯioœuy"

# Motorlar aynı sesi farklı yazıyor, kıyas için ortak yazıma indiriyoruz.
# k/c, ɡ/ɟ ve uzunluk farkı bilerek korunuyor.
ORTAK = {
    "ɫ": "l", "ɛ": "e", "æ": "e", "ɪ": "i", "ʊ": "u", "ɔ": "o", "ʏ": "y",
    "ø": "œ", "ɑ": "a", "r": "ɾ", "g": "ɡ", "ʤ": "dʒ", "ʧ": "tʃ", "\u0361": "",
}


def oku(ad):
    with open(BURASI / "veri" / ad, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def kucult(metin):
    return metin.replace("I", "ı").replace("İ", "i").lower()


def sade_metin(metin):
    # boşluk ve noktalama farkı hata sayılmasın
    return "".join(h for h in kucult(metin) if h.isalnum())


def ortak_yazim(fonem):
    fonem = unicodedata.normalize("NFC", fonem)
    for eski, yeni in ORTAK.items():
        fonem = fonem.replace(eski, yeni)
    return re.sub(r"[\s.ˌ]", "", fonem)


def vurgu_sondan(fonem):
    if "ˈ" not in fonem:
        return None
    return sum(h in UNLULER for h in fonem.rsplit("ˈ", 1)[1])


def dene(islev, girdi):
    try:
        return islev(girdi)
    except Exception as hata:
        return f"HATA: {hata}"


def olc(motor):
    satirlar = []

    def ekle(olcu, kategori, girdi, beklenen, cikan, dogru):
        satirlar.append(dict(olcu=olcu, kategori=kategori, girdi=girdi,
                             beklenen=beklenen, cikan=cikan, dogru=dogru))

    if motor.normallestir:
        for s in oku("normalizasyon.tsv"):
            cikan = dene(motor.normallestir, s["girdi"])
            kabul = [sade_metin(k) for k in s["beklenen"].split("|")]
            ekle("normalizasyon", s["kategori"], s["girdi"], s["beklenen"],
                 cikan, sade_metin(cikan) in kabul)

    for s in oku("okunus.tsv"):
        cikan = dene(motor.fonemle, s["yazım"])
        ortak = ortak_yazim(cikan)
        ekle("fonem", s["kategori"], s["yazım"], s["fonem"], cikan,
             ortak.replace("ˈ", "") in s["fonem"].split("|"))
        if s["vurgu_sondan"] != "-":
            ekle("vurgu", s["kategori"], s["yazım"],
                 f"sondan {s['vurgu_sondan']}. hece", cikan,
                 vurgu_sondan(ortak) == int(s["vurgu_sondan"]))
    return satirlar


def ozetle(satirlar):
    ozet = {}
    for s in satirlar:
        for ad in (s["kategori"], "TOPLAM"):
            d = ozet.setdefault(f"{s['olcu']} / {ad}", [0, 0])
            d[0] += s["dogru"]
            d[1] += 1
    return dict(sorted(ozet.items(), key=lambda x: (x[0].split(" / ")[0], "TOPLAM" in x[0])))


def main():
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("--motor", choices=MOTORLAR, required=True)
    ayristirici.add_argument("--adim", default="deneme", help="rapor adına eklenir")
    arg = ayristirici.parse_args()

    satirlar = olc(MOTORLAR[arg.motor]())
    ozet = ozetle(satirlar)
    RAPORLAR.mkdir(exist_ok=True)
    onceki = sorted(RAPORLAR.glob(f"*_{arg.motor}_*.json"))
    eski = json.loads(onceki[-1].read_text(encoding="utf-8")) if onceki else None

    cikti = [f"# {arg.adim} ({arg.motor})", "", "| Ölçü | Doğru | Önceki |", "|---|---|---|"]
    for ad, (dogru, toplam) in ozet.items():
        o = eski["ozet"].get(ad) if eski else None
        cikti.append(f"| {ad} | {dogru}/{toplam} | {f'{o[0]}/{o[1]}' if o else '-'} |")

    if eski:
        dogruydu = {(s["olcu"], s["girdi"]) for s in eski["satirlar"] if s["dogru"]}
        bozulan = [s for s in satirlar if not s["dogru"] and (s["olcu"], s["girdi"]) in dogruydu]
        cikti += ["", "## Bozulanlar", ""]
        cikti += [f"- {s['olcu']}: {s['girdi']}" for s in bozulan] or ["Yok."]
    ekran = "\n".join(cikti)

    yanlis = [s for s in satirlar if not s["dogru"]]
    cikti += ["", "## Yanlışlar", "", "| Ölçü | Girdi | Beklenen | Çıkan |", "|---|---|---|---|"]
    for s in yanlis:
        beklenen = s["beklenen"].replace("|", " veya ")
        cikti.append(f"| {s['olcu']} | {s['girdi']} | {beklenen} | {s['cikan']} |")

    adim = re.sub(r"[^\w-]+", "-", arg.adim)
    ad = f"{datetime.now():%Y%m%d-%H%M%S}_{arg.motor}_{adim}"
    (RAPORLAR / f"{ad}.md").write_text("\n".join(cikti) + "\n", encoding="utf-8")
    (RAPORLAR / f"{ad}.json").write_text(
        json.dumps({"ozet": ozet, "satirlar": satirlar}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(ekran + f"\n\nRapor: raporlar/{ad}.md")


if __name__ == "__main__":
    main()
