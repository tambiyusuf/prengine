---
name: prengine
description: >-
  Türkçe metni seslendirme (TTS) modeline hazırlar (sayı, tarih, kısaltma okunuşu, vurgulu IPA)
  ve ham ses kayıtlarından TTS eğitim veri seti üretir. Türkçe TTS, fonemleştirme (G2P), metin
  normalizasyonu ya da Türkçe ses veri seti işlerinde kullan. Turkish text normalization,
  grapheme-to-phoneme (IPA with stress) and TTS dataset preparation in Python, with profiles for
  Kokoro, StyleTTS 2, Piper, VITS, F5-TTS and XTTS. Use when a task involves Turkish TTS,
  phonemization or speech datasets.
license: MIT
---

# prengine kullanım rehberi

Bu dosya, prengine'i kendi projesinde kullanan yapay zekâ asistanları içindir.

prengine iki iş yapar:

1. **Metin:** Türkçe yazıyı TTS modelinin okuyacağı biçime çevirir.
2. **Veri seti:** Ham ses kayıtlarını böler, yazıya döker, denetler ve eğitim klasörüne çevirir.

Ses üretmez ve model eğitmez. Kullanıcı bunları istiyorsa ayrıca bir TTS modeli gerekir; prengine onun önündeki adımdır.

## Kurulum

Python 3.10 veya üzeri gerekir. İşe yeten en küçük kurulumu seç:

| İş | Kurulum |
|---|---|
| Yalnız metin | `pip install prengine` (ek paket kurmaz) |
| Ses bölme ve standarda getirme | `pip install "prengine[audio]"` |
| Sesi yazıya dökme | `pip install "prengine[stt]"` (`audio` ekini de kurar) |

Ayrıca `ffmpeg` ya da `espeak-ng` kurma, gerekmez.

## Hangi işlev?

| İstenen | Kullan |
|---|---|
| Metni bir TTS modeline vermek | `prepare(metin, profil)` |
| Yalnız okunur yazı ("3" → "üç") | `normalize_text(metin)` |
| Modelden bağımsız IPA | `to_ipa(metin)`, vurgusuz için `stress=False` |
| Uzun metni parçalara ayırmak | `chunk_text(metin, max_chars=250)` |
| Heceleme, vurgulu heceyi gösterme | `syllabify(sözcük)`, `add_stress(sözcük)` |
| Ham kayıttan eğitim klasörü | `prengine build` |

## Metin

```python
from prengine import add_stress, chunk_text, normalize_text, prepare, syllabify, to_ipa

normalize_text("5 Mart 2026'da %25 zam geldi.")
# 'beş Mart iki bin yirmi altıda yüzde yirmi beş zam geldi.'

to_ipa("Dr. Ayşe 3 kitapla geldi.")
# 'dokˈtoɾ ajˈʃe ˈytʃ ciˈtapla ɟelˈdi.'

prepare("Dr. Ayşe 3 kitapla geldi.", "kokoro")
# 'dokˈtoɾ ajˈʃe ˈyʧ ciˈtapla ɟelˈdi.'

prepare("Dr. Ayşe 3 kitapla geldi.", "xtts")
# 'Doktor Ayşe üç kitapla geldi.'

syllabify("Türkiye")
# ['Tür', 'ki', 'ye']

add_stress("Türkiye")
# 'ˈTürkiye'
```

`ˈ` işareti vurgulu hecenin başına gelir.

### Profiller

| Profil | `prepare` çıktısı | Vurgu | Hız (Hz) |
|---|---|---|---:|
| `kokoro` | IPA | evet | 24000 |
| `styletts2` | IPA | evet | 24000 |
| `piper` | IPA | evet | 22050 |
| `vits` | IPA | hayır | 22050 |
| `f5tts` | yazı | hayır | 24000 |
| `xtts` | yazı | hayır | 22050 |

Liste kodda `list_profiles()` ile, ayrıntılar `get_profile(ad)` ile alınır. Başka profil adı uydurma; model listede yoksa `to_ipa` ya da `normalize_text` çıktısını kullan.

### Uzun metin

Önce ham metni böl, sonra her parçayı ayrı hazırla:

```python
metin = "Dr. Ali saat 9'da geldi. 2 saat bekledi. Sonra gitti."

[prepare(parca, "xtts") for parca in chunk_text(metin, max_chars=40)]
# ['Doktor Ali saat dokuzda geldi. iki saat bekledi.', 'Sonra gitti.']
```

`max_chars` ham metni sayar. Sayılar açılınca parça uzar; modelin kesin bir sınırı varsa pay bırak.

### Yanlış okunan sözcükler

Marka, yabancı ad ve kısaltmalar için `custom_dict` ver. Değer, sözcüğün Türkçe okunuşunun düz yazısıdır, IPA değildir:

```python
normalize_text("NVIDIA'nın 3 kartı", custom_dict={"Nvidia": "envidya"})
# "envidya'nın üç kartı"
```

- Kesmeyle ayrılan ek korunur.
- Küçük harf içeren anahtar (`Nvidia`) her yazımı bulur. Tamamı büyük anahtar (`IT`) yalnız büyük yazımı bulur.
- Komut satırında aynı iş `--dict sozluk.tsv` ile yapılır. Her satır: yazım, sekme, okunuş.

### Tanınmayan semboller

`prepare`, emojiyi ve modelin tanımadığı sembolleri atlar, atladıklarını tek bir `UserWarning` ile bildirir. Bu uyarıyı susturma, kullanıcıya göster. Atlama yerine hata istenirse `strict=True` ver, `ValueError` bütün sembolleri yerleriyle yazar.

## Sık yapılan hatalar

- **Çıktıyı yeniden işlemek.** `to_ipa` ve `prepare` ham metin ister, normalizasyonu kendileri yapar. IPA'yı `prepare` işlevine vermek onu bozar.
- **İkinci bir fonemleştirici çalıştırmak.** IPA üreten profillerde modelin kendi fonemleştiricisini (espeak gibi) kapat, çıktıyı hazır fonem olarak ver. Piper eğitiminde bunun için `--data.phoneme_type text` gerekir.
- **Eğitimde ve seslendirmede farklı hazırlık.** İkisinde de aynı prengine sürümünü, aynı profili ve aynı `custom_dict` sözlüğünü kullan.
- **Profili dil desteği sanmak.** Profil yalnız sembolleri modele uydurur. Türkçe veriyle eğitilmemiş bir model bu çıktıyla Türkçe öğrenmiş olmaz; bunu kullanıcıya baştan söyle.
- **Komutu metinsiz çağırmak.** `normalize`, `ipa`, `prepare` ve `chunk` metin verilmezse standart girdiyi bekler, takılmış görünür.

## Komut satırı

```bash
prengine normalize "Bugün 3 elma aldık."
# Bugün üç elma aldık.

prengine ipa "Annesi 3 kitapla geldi."
# ˈannesi ˈytʃ ciˈtapla ɟelˈdi.

prengine prepare "Çok güzel…" --profile piper
# ˈtʃok ɟyˈzel.
```

Çok satırlı dosyada her satırı ayrı işlemek için: `prengine prepare --profile kokoro < metin.txt > hazir.txt`

Başarıda çıkış kodu 0, hatada 2'dir. Hata mesajları Türkçedir; neyin, nerede ve nasıl düzeltileceğini yazar. Tahmin yürütmeden önce mesajı oku. Bütün seçenekler: `prengine build --help`.

## Veri seti

### Kayıtları yerleştir

```text
ham_kayitlar/
  ayse/ders1.mp3
  ayse/ders2.m4a
  mehmet/soylesi.wav
```

İlk alt klasörün adı konuşmacıdır. Tek konuşmacı varsa alt klasör gerekmez. Kısa bir kaydın doğru yazısı zaten varsa yanına aynı adlı `.txt` koy; o kayıt bölünmez, yazı olduğu gibi kullanılır.

### Modeli seç

Yazıya dökmek için sherpa-onnx biçiminde bir Whisper modeli gerekir. prengine modeli kendisi indirmez. Önerilen `turbo` 564 MB'tır ve yaklaşık 2,2 GB bellek ister; indirmeden önce kullanıcıya sor:

```bash
wget https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-turbo.tar.bz2
tar xf sherpa-onnx-whisper-turbo.tar.bz2
```

`.pt`, `ggml`, `gguf` ve faster-whisper modelleri çalışmaz. `tiny` ve `base` Türkçe eğitim verisi için çok hatalıdır. Ses ve yazı bilgisayardan çıkmaz.

### Çalıştır

```bash
prengine build ham_kayitlar dataset --profile kokoro --model sherpa-onnx-whisper-turbo
```

Ekran kartsız bilgisayarda yazıya dökme uzun sürebilir. Yarıda kesilirse aynı komut kaldığı kayıttan sürer.

| Çıktı | İçerik |
|---|---|
| `dataset/rapor.md` | Süreler, konuşmacılar, alınmayan parçalar. Önce bunu oku |
| `dataset/parcalar/` | Ses parçaları, yazıları (`.txt`) ve `kontrol.tsv` |
| `dataset/kokoro/` | Eğitim kodunun okuduğu klasör, adı profilden gelir |

### Denetle ve yenile

Yazıları model yazdığı için yanlış olabilir, otomatik denetim tek sözcüklük yanlışları görmez. Kullanıcıya parçaları dinlemesini söyle, sonra:

1. Yanlış yazıyı `dataset/parcalar/` içindeki `.txt` dosyasında düzelt.
2. Şüpheli parça için `kontrol.tsv` dosyasının yalnız `karar` sütununa `tut` ya da `at` yaz.
3. Aynı `build` komutunu yeniden çalıştır. Kayıtlar yeniden işlenmez, veri seti yenilenir.

Dinlemediğin bir parçaya kendi başına `tut` yazma ve yazısını sese bakmadan "düzeltme"; karar kullanıcınındır. `manifest.jsonl` ve `dataset/kokoro/` her seferinde yeniden kurulur, elle değiştirme.

### Bilmen gerekenler

- Çıktı klasörü kayıtların klasörünün içinde olamaz. Özgün kayıtlar değişmez.
- `--min-sec` ve `--max-sec` ilk çalıştırmada belirlenir. Değiştirmek için yeni bir çıktı klasörü ver.
- Aynı klasörde başka bir `--profile` verilirse parçalar yeniden kullanılır.
- Çıkış kodu 2, bir kaydın alınamadığını da gösterebilir. Diğer kayıtlar işlenmiştir, nedeni `rapor.md` dosyasındadır.
- Yalnız bir kullanılabilir parça varsa doğrulama listesi boş kalır.
- `f5tts` çıktısındaki `metadata.csv` bilgisayardaki tam klasör yolunu içerir. Klasör taşınırsa yeniden aktar, dosyayı olduğu gibi paylaşma.
- StyleTTS 2 eğitimi ayrıca genel metinlerden oluşan bir `OOD_data` dosyası ister, prengine bunu üretmez.
- Kullanıcının sesi ve yazıları kişisel veridir. İzinsiz bir yere yükleme, git'e ekleme.

### Adımları ayrı çalıştır

`build` yetmezse aynı işi parça parça yapan komutlar: `standardize`, `split`, `transcribe`, `manifest`, `check`, `export`. Hazır ses ve `.txt` çiftleri varsa yalnız son ikisi yeter:

```bash
prengine check parcalar/
prengine export parcalar/ cikti/ --profile piper
```

`export` dolu bir klasöre yazmaz. `--format huggingface` her profille Hugging Face düzeni verir.

Python'dan:

```python
from prengine.audio import load_transcriber
from prengine.pipeline import build_dataset


def veri_seti_kur():
    yaziya_dok = load_transcriber("sherpa-onnx-whisper-turbo")
    sonuc = build_dataset("ham_kayitlar", "dataset", "kokoro", transcribe=yaziya_dok, progress=print)
    if sonuc.export is None:
        raise SystemExit("Kullanılabilir parça yok, dataset/rapor.md dosyasına bakın.")
    print(len(sonuc.export.train), len(sonuc.export.validation), sonuc.suspicious)
```

`transcribe` yerine `Audio` alıp metin dönen kendi işlevini de verebilirsin.

## Sınırlar

- Listede olmayan yer adlarında ve yabancı kökenli sözcüklerde vurgu yanlış olabilir.
- Büyük harfli sözcükten önceki sıra sayısı yalnız bilinen adlarda sıra okunur (`2. Dünya Savaşı`, `5. Cadde`, `3. Bölüm`). Kişi adlarında düz sayı kalır: `4. Murat` → `dört. Murat`. Metinde `Dördüncü` ya da `IV.` yaz.
- Aynı yazılıp farklı okunan sözcükler bağlama göre ayrılmaz.
- IBAN, koordinat ve harita ölçeği okunmaz, yazıldığı gibi kalır.
- Web adresinde `?` ve `#` sonrası okunmaz.
- Bölme yalnız ses düzeyine bakar. Arkada müzik ya da başka konuşma varsa sözcük ortasından kesebilir.

Okunuş kullanıcı için önemliyse birkaç örnek cümlenin çıktısını göster ve onaylat.
