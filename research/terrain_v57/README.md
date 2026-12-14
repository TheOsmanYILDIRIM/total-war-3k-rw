# V50–V52 onaylı arazi görselleri

20 px native tile, 60 px macro. Ana harita değiştirilmez.

- `V48_coast.zip`: yalnız üç özgün kaynak doku; V48 TMX dahil değildir.
- `V50_test`: V50 özgün üretim kodu, onaylı görseller, ek olarak 1024 makro/6039 tile tam faz atlası ve eşlemesi.
- `V51_orman`: özgün orman ve çimen PNG, üretim kodu, atlaslar ve makro eşlemesi.
- `V52_karisim`: dört yoğunluklu birleşim kodu, onaylı görseller, 224 kullanılan makro/1097 native tile atlası ve eşlemesi. V52 atlası bütün 4^4 köşe kombinasyonlarını kapsamaz; gerekli yeni makrolar aynı renderer ile üretilebilir.

Yeniden üretim (Python, Pillow, NumPy, SciPy):

```sh
python V50_test/build_preview.py
python V50_test/export_atlas.py
python V51_orman/build_forest.py
python V52_karisim/build_mix.py
```

V50/V51/V52 özgün çıktıları temiz çalışma alanında yeniden üretildi ve bayt düzeyinde eşleşti. Gerçek RW/Android testi yapılmadı. `SHA256SUMS` bütün paket dosyalarını kapsar (kendisi hariç).

# V57 onaylı dağlar

V57 son seçilen atlas. V55/V56 kaynakları yalnız kıyaslama geçmişi; aktif değiller. V53 atlası yalnız V57'nin renk eşleme referansı. Kaynak görsel 1254×1254 RGBA, 16 model, 40–200 px seçili boyutlarda 91 varyasyon, 20 px native tile; 2310 benzersiz tile (boş dahil). 54 yerleşim, su taşması 0, kaynak makro ve tek katman pilot rekonstrüksiyonu piksel eşit; pilot 649 tile, 11 katmanlı model yerleşimi ile tek katman görsel ortalama RGB farkı 0.0021 (maksimum 2). 49321 kromatik kenar artığı temizlendi. Tek sağ kenar tüyletildi. Ana V47 TMX değişmedi; RW motor bütçesi, gerçek harita entegrasyonu ve Android performans testi açık.

```sh
python V57_dag/build_mountains.py
```

V57 yeniden üretiminde bütün üretim dosyaları SHA256 birebir eşleşti. Karşılaştırma PNG'leri arşivlenmiştir, üretim betiği tarafından yeniden oluşturulmaz.
