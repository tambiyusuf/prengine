# prengine

Türkçe metni konuşma sentezi (TTS) modeline gitmeden önce hazırlar: sayı ve kısaltmaları sözlü biçime çevirir, vurgu ve hece kurallarıyla okunuş IPA’sı üretir, isteğe bağlı olarak model sözlüğüne sığdırır. Model eğitmez, ses üretmez.

## Kurulum

```bash
pip install prengine
```

Geliştirme için: `pip install -e ".[dev]"`

## API

| İşlev | Açıklama |
|---|---|
| `normalize_text` | Yazıyı konuşulacak Türkçe metne çevirir |
| `to_ipa` | Normalize edilmiş metinden IPA (vurgulu) üretir |
| `syllabify` | Sözcüğü hecelere böler |
| `add_stress` | Yazımda vurgulu heceyi `ˈ` ile işaretler |

`prepare(metin, profil)` aynı zinciri çalıştırıp çıktıyı hedef modele göre filtreler ve sembol eşler.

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

| Profil | Girdi | Vurgu | Örnek hız (Hz) | Kaynak |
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

Komut: `python olcum/olc.py --motor yerel --adim 10`

**Dış sınav:** `turkce-tts-sinav` 0.1.2 (2026-12-28). Vikisözlük ve üçüncü parti normalizasyon örnekleriyle karşılaştırma; rakipler aynı pakette.

| Ölçü | 0.1.0 (bu sürüm) | Önceki (09d sonrası, 2026-12-27) |
|---|---:|---:|
| Literatür vurgu (kural+sezer) | 73/123 | 54/123 |
| Vikisözlük vurgu (kesin) | 241/1234 | 188/1234 |
| Okunuş tam eşleşme | %62,2 | %62,2 |
| Normalizasyon | 49/145 | 39/145 |

Literatür vurgu (türe göre, 0.1.0): belirsiz 0/8, kural 69/90, sezer 4/33, sözlük 21/43.

Düşük kalan başlıklar bilinçli sınır: Vikisözlük kesin vurguda çoğunlukla son hece dışı beklenen özel adlar; okunuşta `œ→ø` dışı farklar; normalizasyonda IBAN, koordinat ve benzeri kapsam dışı türler.

## Bilinen sınırlar

Listede olmayan yer adları ve yabancı kökenli sözcüklerde vurgu hatalı kalabilir.

`kapatma` gibi iki okunuşlu sözcükler şimdilik tek vurgu kuralına bağlanır; bağlam ayrımı yok.

E-posta, web adresi, coğrafi koordinat, IBAN ve harita ölçeği (ör. `1:1.000.000`) okunmaz; yazıldığı gibi kalır.