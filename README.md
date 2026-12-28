# prengine

Ham Türkçe ses kayıtlarını TTS eğitimine hazır veri setine çevirmek için geliştirilen araç. Henüz erken aşamada, kurulabilir sürümü yok.

## Komut satırı

Kurulumdan sonra:

```bash
pip install -e .
prengine normalize "Bugün 3 elma aldık."
# Bugün üç elma aldık.

prengine ipa "Annesi 3 kitapla geldi."
# ˈannesi ˈytʃ ciˈtapla ɟelˈdi.

prengine prepare "Çok güzel…" --profile piper
# ˈtʃok ɟyˈzel.
```

Metin verilmezse komutlar standart girdiden satır satır okur.

## Ölçüm

`olcum/veri` altındaki küçük test seti, metni okunuşa çeviren motorları karşılaştırır:

```
python olcum/olc.py --motor espeak --adim ilk-olcum
```

Sonuç ekrana yazılır, ayrıntılı rapor yereldeki `raporlar/` klasörüne düşer.
`espeak` motoru için `pip install phonemizer-fork espeakng-loader` gerekir.

## Bilinen sınırlar

`kapatma` gibi hem emir kipi hem ad olan sözcükler şimdilik ad gibi vurgulanır; bağlam ayrımı yok.
E-posta, web adresi, coğrafi koordinat, IBAN ve harita ölçeği (ör. 1:1.000.000) okunmaz; yazıldığı gibi kalır.
