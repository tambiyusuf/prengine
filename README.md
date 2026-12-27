# prengine

Ham Türkçe ses kayıtlarını TTS eğitimine hazır veri setine çevirmek için geliştirilen araç. Henüz erken aşamada, kurulabilir sürümü yok.

## Ölçüm

`olcum/veri` altındaki küçük test seti, metni okunuşa çeviren motorları karşılaştırır:

```
python olcum/olc.py --motor espeak --adim ilk-olcum
```

Sonuç ekrana yazılır, ayrıntılı rapor yereldeki `raporlar/` klasörüne düşer.
`espeak` motoru için `pip install phonemizer-fork espeakng-loader` gerekir.

## Bilinen sınırlar

`kapatma` gibi hem emir kipi hem ad olan sözcükler şimdilik ad gibi vurgulanır; bağlam ayrımı yok.
