# prengine

**0.1.1 deneme sürümüdür;** API ve ölçüm sonuçları değişebilir.

Türkçe metni konuşma sentezi (TTS) modeline gitmeden önce hazırlar: sayı ve kısaltmaları sözlü biçime çevirir, vurgu ve hece kurallarıyla okunuş IPA’sı üretir, isteğe bağlı olarak model sözlüğüne sığdırır. Model eğitmez, ses üretmez.

## Değişiklikler

**0.1.1:** Günlük metinlerde sayı, birim, para ve kısaltma okunuşları genişletildi; ek çözümlemesiyle vurgu (ör. `olmadı`, `bitiremedim`) iyileşti; `5 Cem` gibi bağlamda yanlış «derece» okunuşu düzeltildi.

## Kurulum

```bash
pip install prengine
```

Geliştirme için: `pip install -e ".[dev]"`

Python **3.10** veya üzeri gerekir (`requires-python` ile aynı).

## API

| İşlev | Açıklama |
|---|---|
| `normalize_text` | Yazıyı konuşulacak Türkçe metne çevirir |
| `to_ipa` | Metinden vurgulu IPA üretir; sayı ve kısaltmaları kendisi açar |
| `syllabify` | Sözcüğü hecelere böler |
| `add_stress` | Yazımda vurgulu heceyi `ˈ` ile işaretler |

`prepare(metin, profil)` aynı zinciri çalıştırır, sembolleri modele göre eşler; modelin tanımadığı bir sembol kalırsa `ValueError` verir.

### Örnekler

```python
from prengine import normalize_text, to_ipa, syllabify, add_stress, prepare

normalize_text("Bugün 3 elma aldık.")
# 'Bugün üç elma aldık.'

to_ipa("Annesi 3 kitapla geldi.")
# 'ˈannesi ˈytʃ ciˈtapla ɟelˈdi.'

syllabify("Türkiye")
# ['Tür', 'ki', 'ye']

add_stress("Türkiye")
# 'ˈTürkiye'

prepare("Çok güzel…", "piper")
# 'ˈtʃok ɟyˈzel.'

prepare("İstanbul'da yaşıyoruz.", "kokoro")
# 'isˈtanbulda jaˈʃɯjoɾuz.'
```

## Komut satırı

```bash
prengine normalize "Bugün 3 elma aldık."
# Bugün üç elma aldık.

prengine ipa "Annesi 3 kitapla geldi."
# ˈannesi ˈytʃ ciˈtapla ɟelˈdi.

prengine prepare "Çok güzel…" --profile piper
# ˈtʃok ɟyˈzel.
```

Metin argümanı verilmezse komutlar standart girdiden satır satır okur.

## Profiller

| Profil | Girdi | Vurgu | Örnekleme hızı (Hz) | Kaynak |
|---|---|---|---:|---|
| `kokoro` | fonem | evet | 24000 | hexgrad/Kokoro-82M |
| `styletts2` | fonem | evet | 24000 | StyleTTS2 |
| `piper` | fonem | evet | 22050 | piper1-gpl |
| `vits` | fonem | hayır | 22050 | kullanıcı sembol listesi |
| `f5tts` | metin | hayır | 24000 | F5-TTS |
| `xtts` | metin | hayır | 22050 | Coqui XTTS |

## Ölçüm

**Yerel set (`olcum/veri`, geliştirme sırasında kullanılan denek set):**

| Alan | Sonuç |
|---|---:|
| Normalizasyon | 27/27 |
| Fonem (IPA) | 64/64 |
| Vurgu hecesi | 63/63 |

Komut: `python olcum/olc.py --motor yerel --adim 0.1.1`

**Dış sınav:** `turkce-tts-sinav` 0.1.2 (2026-12-28). Vikisözlük ve üçüncü parti normalizasyon örnekleriyle karşılaştırma.

| Ölçü | Sonuç |
|---|---:|
| Literatür vurgu (kural+sezer) | 75/123 |
| Vikisözlük vurgu (kesin) | 251/1234 |
| Okunuş tam eşleşme | %62,2 |
| Okunuş (œ→ø) | %65,8 |
| Normalizasyon | 51/145 |

Literatür vurgu (türe göre): belirsiz 0/8, kural 71/90, sezer 4/33, sözlük 22/43.

Vikisözlük ve okunuş başlıklarında listede olmayan özel adlar, yabancı kökenli sözcükler ve bazı sayı biçimleri henüz eksik; yalnızca IBAN, koordinat ve benzeri türler bilerek kapsam dışı bırakılır.

## Bilinen sınırlar

Listede olmayan yer adları ve yabancı kökenli sözcüklerde vurgu hatalı kalabilir.

`kapatma` gibi iki okunuşlu sözcükler şimdilik tek vurgu kuralına bağlanır; bağlam ayrımı yok.

E-posta, web adresi, coğrafi koordinat, IBAN ve harita ölçeği (ör. `1:1.000.000`) okunmaz; yazıldığı gibi kalır.

## Lisans

Bu proje [MIT Lisansı](LICENSE) ile dağıtılır. Telif (c) prengine katkıcıları.