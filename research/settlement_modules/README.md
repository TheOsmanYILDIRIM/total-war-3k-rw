# Han şehir modülleri — konutlar

Onaylı ilk renk kalibrasyonu ve %100 önizleme ölçeği korunur. PNG'ler temiz, yüksek çözünürlüklü RGBA kompozisyon kaynaklarıdır; oyun paketine doğrudan eklenmez. Her modelde front/right/rear/left = 0/90/180/270° saat yönünde model rotasyonu; kamera ortografik 60° yükseliş, güneyden doğuya 10° azimut, roll 0. Gerçek AI görüntüsünün matematiksel kamera uyumu ve anchor kalibrasyonu henüz doğrulanmış değildir. Home B sağ görünümün üst mahya ucu kaynakta hafif kesik.

`ground_shadow.py` onaylı V4 karşılaştırmasının ikinci satırındaki zemin gölgesi algoritmasını ayrı gölge ve mimari katmanlar olarak üretir. Kullanım: `layers('Thatch A', 0, root=Path('research/settlement_modules'))`. Model adları Thatch A, Thatch B, Tile A, Tile B. 2.8 piksel/model birimi, %100 ekran önizlemesine ait; başka ölçek bilinçli olarak reddedilir. Nihai kent bileşimi için footprint/anchor kalibre edilmeli ve gölge ölçeklenmelidir. Ek yüzey kontrastı veya alternatif çatı renkleri uygulanmaz. Kamera ve gölge kaynakları ile 16 RGBA görünümü yerel olarak okunup 16 gölge/mimari katmanı oluşturuldu. Motor entegrasyonu veya CI yapılmadı.

## Orijinal kaynaklar (Drive)

- [thatch_a ZIP](https://drive.google.com/file/d/1ELQm4TuJddYxhu6WHL2NQkJUN_xh93Le/view) — SHA-256 `6c1aae852b19350a55c0a59b31688f75c7ad2a00a304583e9b11e02a765f08d2`
- [thatch_b ZIP](https://drive.google.com/file/d/188PdEuB3AKnFACaWE5mIALrSh-8GqMkf/view) — SHA-256 `fa1a3d80443b2bf1e66ccc12c657965aa4c9fae367629caced54537fcdb71c2d`
- [home_a ZIP](https://drive.google.com/file/d/1ZTbjcpeOuXzONOg6i4CfvG2b0OLnab4Z/view) — SHA-256 `5407958a097b71dcf8810efccbcb2f0bbee52b25c537f8b7bd77aa307e7890c5`
- [home_b ZIP](https://drive.google.com/file/d/1gMTB2ZeEwfjYCGJ3enqt-bqz4JHdn_sk/view) — SHA-256 `46be35d44e0b95d15edfedb02fa5e5440d18b03e28c3813d6b77108e9df55a75`

Kroki `research/settlement_plan_han.py` korunur. Yeni şehir RGBA kompozitleri ve oyun entegrasyonu ayrı kabul aşamasıdır.
