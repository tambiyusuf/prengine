# prengine

![prengine: Türkçe metni ve ses kayıtlarını TTS modellerine hazırlar](https://raw.githubusercontent.com/tambiyusuf/prengine/main/gorsel/prengine-logo.png)

**0.4.1 deneme sürümüdür;** API ve ölçüm sonuçları değişebilir.

Türkçe metni konuşma sentezi (TTS) modeline gitmeden önce hazırlar: sayı ve kısaltmaları sözlü biçime çevirir, vurgu ve hece kurallarıyla okunuş IPA’sı üretir, isteğe bağlı olarak model sözlüğüne sığdırır. Ham ses kayıtlarını da böler, yazıya döker, denetler ve eğitim veri setine çevirir. Model eğitmez, ses üretmez.

## Değişiklikler

**0.4.1:** Yapay zekâ asistanları için kullanım rehberi eklendi ve paketin içine kondu. `2. Dünya Savaşı`, `5. Cadde` gibi büyük harfli adlardan önceki sayı artık sıra okunur (`ikinci Dünya Savaşı`).

**0.4.0:**

- `check` komutu yazısı sese uymayan parçaları nedeniyle listeler, hiçbir dosyayı silmez.
- `export` komutu parçaları StyleTTS 2, Kokoro, Piper, F5-TTS, XTTS ve Hugging Face için eğitim klasörüne çevirir.
- `build` komutu ham kayıttan eğitim klasörüne bütün adımları tek seferde çalıştırır.

**0.3.0:**

- `prengine[audio]` ile `standardize`: kaydı tek kanala, aynı örnekleme hızına ve ses seviyesine (LUFS) getirir.
- Uzun kaydı nefes aralarından 2–12 saniyelik parçalara bölen `split`; ek paket istemez, konuşmayı ses düzeyinden bulur.
- `manifest` komutu parça yazılarından `manifest.jsonl` kayıt defterini kurar (ses eki gerekmez).
- `prengine[stt]` ile yerel modelle `transcribe`; cümle sonundan bölen `split --model` (ses bilgisayardan çıkmaz).
- CLI izin, yol ve okuma hatalarında neyin yanlış gittiğini açıklar.
- Harf harf okunan kısaltmada ek son harfe bitişir (`TBMM'nin` → `te be me menin`); `lira` ilk hecede vurgulanır.

**0.2.1:** Hata ve uyarı metinleri Türkçe; her mesajda ne olduğu, konum ve nasıl düzeltileceği yazar. `prepare(strict=False)` atlanan semboller için tek `UserWarning` verir (CLI’da stderr, çıkış kodu 0).

**0.2.0:** Özel sözlük (`custom_dict`), uzun metin parçalama (`chunk_text`), e-posta ve web adresi okunuşu, para birimine uyumlu ekler. `prepare` varsayılan olarak emoji ve modelin tanımadığı sembolleri atlar; `strict=True` ile tek hata mesajında bildirir (önceki sürümdeki gibi anında `ValueError` yoktur).

**0.1.1:** Günlük metinlerde sayı, birim, para ve kısaltma okunuşları genişletildi; ek çözümlemesiyle vurgu (ör. `olmadı`, `bitiremedim`) iyileşti; `5 Cem` gibi bağlamda yanlış «derece» okunuşu düzeltildi.

## Kurulum

```bash
pip install prengine
```

Ses işlevleri (FFmpeg biçimlerini okuma, LUFS normalizasyonu) için:

```bash
pip install "prengine[audio]"
```

Yazıya dökmek için ayrıca:

```bash
pip install "prengine[stt]"
```

Geliştirme için: `pip install -e ".[dev]"` (`dev` eki `audio` bağımlılıklarını da kurar.)

Python **3.10** veya üzeri gerekir (`requires-python` ile aynı).

## Yapay zekâ asistanıyla kullanım

Cursor, Claude Code, ChatGPT gibi bir asistana şunu yapıştırın:

```text
Bu işte prengine kütüphanesini kullan. Önce rehberini oku:
https://raw.githubusercontent.com/tambiyusuf/prengine/main/src/prengine/.agents/skills/prengine/SKILL.md
İşlev ya da profil adı uydurma, rehberdeki "Sık yapılan hatalar" bölümüne uy.
Yapmak istediğim: ...
```

Rehber paketle birlikte kurulur, yani kurduğunuz sürümü anlatır. prengine kurulu projenizde `uvx library-skills` çalıştırırsanız rehber projenin `.agents/skills` klasörüne bağlanır (Claude Code için `uvx library-skills --claude`). Dizin dosyası: [llms.txt](https://raw.githubusercontent.com/tambiyusuf/prengine/main/llms.txt).

## API

| İşlev | Açıklama |
|---|---|
| `normalize_text` | Yazıyı konuşulacak Türkçe metne çevirir; isteğe bağlı `custom_dict` |
| `to_ipa` | Metinden vurgulu IPA üretir; sayı ve kısaltmaları kendisi açar |
| `syllabify` | Sözcüğü hecelere böler |
| `add_stress` | Yazımda vurgulu heceyi `ˈ` ile işaretler |
| `chunk_text` | Metni `max_chars` sınırına göre parçalara böler |

`prepare(metin, profil)` aynı zinciri çalıştırır ve sembolleri modele göre eşler. Varsayılan olarak emoji, başka alfabe ve profilin tanımadığı işaretler atlanır; atlananlar tek bir uyarıda sembol, konum ve profil adıyla bildirilir (CLI stderr, çıkış 0). `strict=True` aynı sembolleri yerleriyle tek `ValueError` içinde bildirir ve nasıl düzeltileceğini yazar. `custom_dict` üç işlevde de kullanılabilir.

### Örnekler

```python
from prengine import normalize_text, to_ipa, syllabify, add_stress, prepare, chunk_text

normalize_text("Bugün 3 elma aldık.")
# 'Bugün üç elma aldık.'

normalize_text("NVIDIA'nın kartı", custom_dict={"Nvidia": "envidya"})
# "envidya'nın kartı"

to_ipa("Annesi 3 kitapla geldi.")
# 'ˈannesi ˈytʃ ciˈtapla ɟelˈdi.'

syllabify("Türkiye")
# ['Tür', 'ki', 'ye']

add_stress("Türkiye")
# 'ˈTürkiye'

prepare("Çok güzel…", "piper")
# 'ˈtʃok ɟyˈzel.'

prepare("🙂 Merhaba café", "kokoro")
# 'ˈmeɾhaba kaˈfe'

prepare("İstanbul'da yaşıyoruz.", "kokoro")
# 'isˈtanbulda jaˈʃɯjoɾuz.'

chunk_text("Dr. Ali geldi. 5. Cadde'de durdu. Sonra gitti.", max_chars=40)
# ["Dr. Ali geldi. 5. Cadde'de durdu.", 'Sonra gitti.']
```

## Komut satırı

```bash
prengine normalize "Bugün 3 elma aldık."
# Bugün üç elma aldık.

prengine ipa "Annesi 3 kitapla geldi."
# ˈannesi ˈytʃ ciˈtapla ɟelˈdi.

prengine prepare "Çok güzel…" --profile piper
# ˈtʃok ɟyˈzel.

prengine normalize "NVIDIA'nın sitesi" --dict sozluk.tsv
# sozluk.tsv: yazım<TAB>okunuş (ör. Nvidia<TAB>envidya)

prengine prepare "🙂 Merhaba" --profile kokoro --strict
# stderr: izin verilmeyen sembol: '🙂' konum 0  →  çıkış kodu 2

prengine chunk "Uzun metin…" --max-chars 40
# her parça ayrı satır
```

`normalize`, `ipa` ve `prepare` için `--dict DOSYA`; `prepare` için `--strict`. Metin argümanı verilmezse `normalize`, `ipa` ve `prepare` standart girdiden satır satır okur; `chunk` tüm girdiyi tek metin sayar (paragraf sınırı satırlar arasında kalır).

## Tek komutla veri seti

`build`, ham kayıtlardan eğitim klasörüne kadar bütün adımları çalıştırır: sesi standarda getirir, böler, yazıya döker, denetler ve seçilen modelin biçiminde yazar. Kurulum: `pip install "prengine[stt]"`; model [aşağıda](#yazıya-dökme) anlatılır.

```bash
prengine build ham_kayitlar/ dataset/ --profile kokoro --model modeller/sherpa-onnx-whisper-turbo
# [1/2] ali/ders1.mp3: işleniyor
# [1/2] ali/ders1.mp3: 42 parça
# …
# 3 parça alınmadı, nedenleri dataset/parcalar/kontrol.tsv dosyasında
# dataset/kokoro (styletts2): 74 eğitim, 4 doğrulama parçası, 9 dk 41 sn; rapor: dataset/rapor.md
```

Tek kayıt ya da klasör verilir. Birden çok konuşmacı varsa her birinin kayıtları kendi adını taşıyan alt klasörde durur.

| Çıktı | İçerik |
|---|---|
| `parcalar/` | Ses parçaları, yazıları ve `kontrol.tsv` |
| `kokoro/` (profilin adı) | Modelin eğitim kodunun okuduğu veri seti |
| `rapor.md` | Süreler, konuşmacılar, elenen ve alınmayan parçalar |
| `durum.json` | Hangi kayıtların bittiği |

- **Düzeltme:** `parcalar/` içindeki `.txt` dosyalarını ya da `kontrol.tsv` kararlarını değiştirip aynı komutu yeniden çalıştırın. Biten kayıtlar yeniden işlenmez, yalnız veri seti yenilenir. Yarıda kesilen çalışma da kaldığı kayıttan sürer.
- **Kendi yazılarınız:** Kısa kaydın yanında aynı adlı `.txt` varsa kayıt bölünmez, o yazı kullanılır. `--model` verilmezse parçalar yazısız kalır; yazıları ekleyip komutu yeniden çalıştırırsınız.
- **Bozuk kayıt:** Diğerlerini durdurmaz, nedeni rapora yazılır ve komut 2 koduyla biter.
- **Başka model:** Aynı klasörde farklı bir `--profile` verilirse parçalar yeniden kullanılır.

```python
from prengine.audio import load_transcriber
from prengine.pipeline import build_dataset

yaziya_dok = load_transcriber("modeller/sherpa-onnx-whisper-turbo")
sonuc = build_dataset("ham_kayitlar", "dataset", "kokoro", transcribe=yaziya_dok)
print(len(sonuc.export.train), sonuc.suspicious)
```

## Ses

`prengine[audio]` kurulu değilse çekirdek metin API’si aynı kalır; ses kodu yalnız ihtiyaç duyulunca yüklenir.

Kayıtları veri seti ve TTS ön işleme için tek biçime getirir: tek kanal, varsayılan 24 000 Hz örnekleme hızı, BS.1770’a göre varsayılan −23 LUFS ses seviyesi; tepe en fazla −1 dBFS. WAV, MP3, FLAC, OGG, M4A ve MP4 gibi FFmpeg’in açabildiği girdiler desteklenir (ayrı `ffmpeg` kurulumu gerekmez).

```python
from prengine.audio import save_wav, standardize_audio

ses = standardize_audio("kayit.wav", sample_rate=24000, loudness=-23.0)
save_wav(ses, "hazir.wav")
```

```bash
prengine standardize kayit.m4a cikti.wav --sample-rate 24000 --loudness -23
# cikti.wav: 12,3 sn, 24000 Hz

prengine split uzun.mp3 parcalar/ --min-sec 2 --max-sec 12
# uzun.mp3: 229 parça, 28 dk 6 sn; 8 parça elendi, 1 dk 12 sn
```

Uzun kayıt `split` ile önce `standardize_audio` ile aynı biçime getirilir, sonra `segment_audio` sessizliklere göre (varsayılan 2–12 saniye) parçalar. Parça sınırı nefes arasıdır, her zaman cümle sonu değildir. Elenen aralıklar konsolda `elendi` satırıyla yazılır; uygun parçalar `kayit_0001.wav` gibi numaralanır.

Her parçanın transkripti, ses dosyasıyla aynı klasörde aynı kök adlı `.txt` dosyasında tutulur (`parcalar/kayit_0001.wav` → `parcalar/kayit_0001.txt`). Metni elle düzenlersiniz; komut yeniden çalışınca defter güncellenir.

```bash
prengine manifest parcalar/ --dict sozluk.tsv
# yazısı yok: kayit_0003.wav
# parcalar: 10 ses, 1 dk 12 sn; 8 yazılı, 2 yazısız
```

Defter `manifest.jsonl` dosyasıdır; satır başına bir JSON kaydı. Örnek:

```json
{"id": "kayit_0001", "audio": "kayit_0001.wav", "duration": 4.2, "speaker": "speaker_0", "text": "Bugün üç elma aldık.", "normalized": "Bugün üç elma aldık.", "ipa": "…", "text_source": "user"}
```

```python
from prengine.audio import segment_audio, standardize_audio

ses = standardize_audio("uzun.m4a")
parcalar = segment_audio(ses, min_sec=2.0, max_sec=12.0)
kullanilan = [p for p in parcalar if not p.reason]
```

**Sınır:** Algılama yalnızca ses düzeyine bakar; müzikli kayıtları, arka plandaki konuşmayı ya da çok gürültülü ortamı konuşmadan ayıramaz, bu tür kayıtlarda sözcük ortasından kesim olabilir.

## Yazıya dökme

Kurulum: `pip install "prengine[stt]"` (`audio` ekini de kurar). Model pakete dahil değildir; sherpa-onnx biçimindeki Whisper ya da NeMo modelini [indirme sayfasından](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models) seçip arşivi açın:

```bash
tar xf sherpa-onnx-whisper-turbo.tar.bz2
```

Ses parçalarına yazı eklemek:

```bash
prengine transcribe parcalar/ --model modeller/sherpa-onnx-whisper-turbo --threads 4 --dict sozluk.tsv
# parcalar: 10 ses; 8 yazıya döküldü, 2 zaten yazılıydı
```

Uzun kaydı cümle sonlarından bölmek ve her parçanın yazısını üretmek:

```bash
prengine split uzun.m4a parcalar/ --model modeller/sherpa-onnx-whisper-turbo --threads 4
# uzun.m4a: 42 parça, 12 dk 4 sn; 21 parça cümle sonunda bitiyor
```

İş bitince model klasörünü silebilirsiniz. Eki kaldırmak için: `pip uninstall sherpa-onnx sherpa-onnx-core`.

```python
from prengine.audio import load_transcriber, segment_by_sentence, standardize_audio

yaziya_dok = load_transcriber("modeller/sherpa-onnx-whisper-medium")
ses = standardize_audio("uzun.m4a")
for parca in segment_by_sentence(ses, yaziya_dok):
    print(parca.text, parca.sentence)
```

`yaziya_dok` yerine `Audio` alıp metin dönen herhangi bir işlev verilebilir, böylece başka bir motor da bağlanır.

| Boy | İndirme (MB) | Sözcük hatası | 1 dakikalık ses | Bellek |
|---|---:|---:|---:|---:|
| tiny | 116 | %80,0 | 6 sn | 0,5 GB |
| base | 208 | %31,7 | 8 sn | 0,6 GB |
| small | 639 | %13,8 | 23 sn | 1,3 GB |
| medium | 1931 | %9,3 | 83 sn | 2,7 GB |
| large-v1 | 1066 | - | - | - |
| large-v2 | 1134 | - | - | - |
| large-v3 | 1068 | %3,7 | 140 sn | 4,9 GB |
| turbo (önerilen) | 564 | %5,8 | 19 sn | 2,2 GB |

Ölçüm FLEURS tr_tr geliştirme bölümünün aynı 30 kaydında (6 dakika), 4 çekirdekli sunucu işlemcisinde, ekran kartsız ve int8 dosyalarla yapıldı; başka bilgisayarda hız değişir. İndirme sayfası: `https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models`.

**Uyarı:** Model yanlış yazabilir, özellikle özel adlarda. tiny ve base eğitim verisi için yetersizdir. Türkçe olmayan ses anlamsız ya da tekrarlı yazı verebilir. Eğitimden önce `.txt` dosyaları dinlenerek düzeltilir.

| Paket | Lisans |
|---|---|
| av (PyAV) | BSD-3-Clause; paketteki FFmpeg LGPL |
| numpy | BSD-3-Clause |
| sherpa-onnx | Apache-2.0 |
| Whisper modelleri (sherpa-onnx arşivi) | MIT |

## Kalite denetimi

Konuşma tanıma modeli bazen aynı cümleyi defalarca yazar, konuşma olmayan yerde "Altyazı M.K." ya da "İzlediğiniz için teşekkür ederim" uydurur, cümlenin bir bölümünü atlar. `check` bu parçaları bulur; ses eki ya da model gerekmez:

```bash
prengine check parcalar/
# kayit_0007 (6,2 sn): "bunu gördük" art arda 4 kez yazılmış
# kayit_0019 (9,8 sn): yazı sese göre kısa, saniyede 4,1 harf (sınır 7,4)
# parcalar: 42 parça; 2 şüpheli, 40 kullanılabilir
```

Hiçbir dosya silinmez. Şüpheliler `parcalar/kontrol.tsv` dosyasına yazılır. Parçayı dinleyip `.txt` dosyasını düzeltin ya da `karar` sütununa `tut` (kullan) veya `at` (kullanma) yazın. Komut yeniden çalışınca kararlar korunur; yazı değişirse eski karar düşer.

Hız sınırı saniyede 5–22 harftir. Konuşmacının en az 20 sorunsuz parçası varsa sınır onun olağan hızının 0,6–1,6 katına daralır.

```python
from prengine.manifest import read_manifest
from prengine.quality import check_records

for parca in check_records(read_manifest("parcalar")):
    if parca.reasons:
        print(parca.id, parca.reasons)
```

FLEURS tr_tr geliştirme bölümündeki 251 kayıtta doğru yazıların hiçbiri şüpheli çıkmadı. Yazısının yarısı silinen 26 kaydın 24'ü, turbo modelinin konuşma içermeyen 60 seste uydurduğu yazıların tamamı yakalandı.

**Sınır:** Tek sözcüklük yanlışlar ve kısa atlamalar bu yolla görülmez; gürültülü ses de denetlenmez.

## Dışa aktarma

`export`, denetimden geçen parçalardan seçilen modelin eğitim kodunun okuduğu klasörü üretir. Şüpheli ve `at` denen parçalar alınmaz, `tut` denenler alınır:

```bash
prengine export parcalar/ dataset/kokoro --profile kokoro
# alınmadı kayit_0007: "bunu gördük" art arda 4 kez yazılmış
# kokoro (styletts2): 39 eğitim, 2 doğrulama parçası, 4 dk 12 sn; 1 parça alınmadı
```

Sesler profilin örnekleme hızında `wavs/` klasörüne yazılır, yazılar o modelin sembollerine çevrilir. Kaynak klasör değişmez, dolu bir klasörün üzerine yazılmaz. Parçaların hızı profilinkiyle aynıysa ses eki gerekmez.

| Biçim | Profiller | Yazılan dosyalar | Eğitim kodu |
|---|---|---|---|
| `styletts2` | `styletts2`, `kokoro` | `train_list.txt`, `val_list.txt` | StyleTTS 2 |
| `piper` | `piper` | `metadata.csv` | piper1-gpl |
| `f5tts` | `f5tts` | `metadata.csv` | F5-TTS `prepare_csv_wavs.py` |
| `coqui` | `xtts`, `vits` | `metadata_train.csv`, `metadata_eval.csv` | Coqui TTS, `coqui` biçimi |
| `huggingface` | hepsi (`--format huggingface`) | `train/`, `validation/`, `metadata.jsonl` | `datasets`, `audiofolder` |

Parçaların yaklaşık %5'i doğrulamaya ayrılır. Aynı kayıttan bölünen parçalar iki tarafa dağılmaz; tek kayıt varsa son parçaları ayrılır. Piper ve F5-TTS doğrulamayı kendisi ayırdığı için tek liste yazılır.

Konuşmacı, parçanın bulunduğu alt klasörün adıdır. StyleTTS 2 numara istediği için adların karşılığı `profile.json` dosyasına yazılır; örnekleme hızı ve profil adı da oradadır.

- **Piper:** Eğitimde `--data.phoneme_type text` verilmeli, yoksa hazır fonemler yeniden çevrilir.
- **StyleTTS 2:** Ayrıca genel metinlerden oluşan bir `OOD_data` dosyası ister, onu kendiniz hazırlarsınız.
- **Kokoro:** Resmi bir eğitim kodu yayımlanmadı. Liste, StyleTTS 2 düzeninde ve Kokoro'nun sembolleriyle yazılır.
- **F5-TTS:** Yalnız tam yol kabul ettiği için `metadata.csv` bilgisayarınızdaki klasör yolunu içerir. Klasörü taşırsanız yeniden aktarın, dosyayı olduğu gibi paylaşmayın.
- **XTTS:** Coqui'nin örnek ayarı 11,6 saniyeden ya da 200 harften uzun parçaları eğitime almaz; `split` için `--max-sec 11` verin. `build` bu profille kendiliğinden 11 saniyede böler.

```python
from prengine.export import export_dataset

sonuc = export_dataset("parcalar", "dataset/piper", "piper")
print(len(sonuc.train), len(sonuc.validation), sonuc.skipped)
```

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

Komut: `python olcum/olc.py --motor yerel --adim 0.2.1`

**Dış sınav:** `turkce-tts-sinav` 0.1.2 (2026-12-29). Vikisözlük ve üçüncü parti normalizasyon örnekleriyle karşılaştırma.

| Ölçü | Sonuç |
|---|---:|
| Literatür vurgu (kural+sezer) | 75/123 |
| Vikisözlük vurgu (kesin) | 251/1234 |
| Okunuş tam eşleşme | %62,2 |
| Okunuş (œ→ø) | %65,8 |
| Normalizasyon | 55/145 |

Literatür vurgu (türe göre): belirsiz 0/8, kural 71/90, sezer 4/33, sözlük 22/43.

Vikisözlük ve okunuş başlıklarında listede olmayan özel adlar, yabancı kökenli sözcükler ve bazı sayı biçimleri henüz eksik; yalnızca IBAN, koordinat ve benzeri türler bilerek kapsam dışı bırakılır.

## Bilinen sınırlar

Listede olmayan yer adları ve yabancı kökenli sözcüklerde vurgu hatalı kalabilir.

`kapatma` gibi iki okunuşlu sözcükler şimdilik tek vurgu kuralına bağlanır; bağlam ayrımı yok.

Coğrafi koordinat, IBAN ve harita ölçeği (ör. `1:1.000.000`) okunmaz; yazıldığı gibi kalır.

Web adreslerinde `?` ve `#` ile sonrası seslendirilmez.

`chunk_text` sınırı ham metni sayar; sayılar açıldıktan sonra parça uzayabilir.

## Lisans

Bu proje [MIT Lisansı](LICENSE) ile dağıtılır. Telif (c) prengine katkıcıları.