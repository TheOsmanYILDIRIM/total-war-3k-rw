# Han şehir modülleri — konutlar

Onaylı ilk renk kalibrasyonu ve %100 önizleme ölçeği korunur. PNG'ler temiz, yüksek çözünürlüklü RGBA kompozisyon kaynaklarıdır; oyun paketine doğrudan eklenmez. Her modelde front/right/rear/left = 0/90/180/270° saat yönünde model rotasyonu; kamera ortografik 60° yükseliş, güneyden doğuya 10° azimut, roll 0. Gerçek AI görüntüsünün matematiksel kamera uyumu ve anchor kalibrasyonu henüz doğrulanmış değildir. Home B sağ görünümün üst mahya ucu kaynakta hafif kesik.

`ground_shadow.py` onaylı V4 karşılaştırmasının ikinci satırındaki zemin gölgesi algoritmasını ayrı gölge ve mimari katmanlar olarak üretir. Kullanım: `layers('Thatch A', 0, root=Path('research/settlement_modules'))`. Model adları Thatch A, Thatch B, Tile A, Tile B. 2.8 piksel/model birimi, %100 ekran önizlemesine ait; başka ölçek bilinçli olarak reddedilir. Nihai kent bileşimi için footprint/anchor kalibre edilmeli ve gölge ölçeklenmelidir. Ek yüzey kontrastı veya alternatif çatı renkleri uygulanmaz. Kamera ve gölge kaynakları ile 16 RGBA görünümü yerel olarak okunup 16 gölge/mimari katmanı oluşturuldu. Motor entegrasyonu veya CI yapılmadı.

## Orijinal kaynaklar (Drive)

- [thatch_a ZIP](https://drive.google.com/file/d/1ELQm4TuJddYxhu6WHL2NQkJUN_xh93Le/view) — SHA-256 `6c1aae852b19350a55c0a59b31688f75c7ad2a00a304583e9b11e02a765f08d2`
- [thatch_b ZIP](https://drive.google.com/file/d/188PdEuB3AKnFACaWE5mIALrSh-8GqMkf/view) — SHA-256 `fa1a3d80443b2bf1e66ccc12c657965aa4c9fae367629caced54537fcdb71c2d`
- [home_a ZIP](https://drive.google.com/file/d/1ZTbjcpeOuXzONOg6i4CfvG2b0OLnab4Z/view) — SHA-256 `5407958a097b71dcf8810efccbcb2f0bbee52b25c537f8b7bd77aa307e7890c5`
- [home_b ZIP](https://drive.google.com/file/d/1gMTB2ZeEwfjYCGJ3enqt-bqz4JHdn_sk/view) — SHA-256 `46be35d44e0b95d15edfedb02fa5e5440d18b03e28c3813d6b77108e9df55a75`

Kroki `research/settlement_plan_han.py` korunur. Yeni şehir RGBA kompozitleri ve oyun entegrasyonu ayrı kabul aşamasıdır.

## 05–11: İşlevsel ve özel binalar (2026-12-18)

Ambar, pazar, atölye: dört yön; yönetim, kışla, tören ve saray: yalnız ön. 16 yeni tam çözünürlük RGBA kaynak ve 16 ayrı gölge + 16 hizalı mimari önizleme katmanı. `camera.json`, `crop_manifest.json`, `ground_preview.json` her modelin kaynak ve önizleme metadata'sıdır. `*_preview.png` düşük çözünürlüklü ekran denemesi (2.8 px/model birimi), nihai kent ölçeği değil. 3B kaynak ve temizleme/gölge üretim betikleri aşağıdaki arşivlerde. Mevcut konut gölge üreticisi yalnız konutlar içindir; diğer binaların farklı footprint/anchor verileri korunur. Renk ve geometri aynen korunmuştur.

- [Ambar](https://drive.google.com/file/d/1hod9ajTmHC1TdIZlW7XJ7hiOOqkEbtk7/view) — SHA-256 `d2dee7aaf7c93b451d120d8f4e94a34584fba8c74d217361406f998ead5279c7`
- [Pazar](https://drive.google.com/file/d/1V0fLIXH5zotok-G6rQyfK3vJiz19rSY-/view) — SHA-256 `89c170db5e5ed1dafeeeb2ea6f424781fbf17ac2d0938988f5104e036d484bbb`
- [Atölye](https://drive.google.com/file/d/1gjc18U0YFmG_yN4m1w5z9ckFJGX5_IIW/view) — SHA-256 `1f7c3f03a528bee317a8e726a711da81ce5efffefbbe091880d69f238dbf9b72`
- [Dört özel bina](https://drive.google.com/file/d/1NEczjuoxsSXDQhNFfGtoCv0u-xnQISpZ/view) — SHA-256 `e0955f0fb76a7f193a91ea373d88fce0844e34224018bc7a047f00e434c1fb07`

**Yerleşim tabanı kararı:** Kullanıcı bina/terrain uyumsuzluğunun engebeli arazi üzerinde yapılan denemeden kaynaklanabileceğini belirtti. Gerçek kent bileşiminde her yerleşim kendi düz, araziye renk uyumlu tabanını kullanacak; bina footprint/anchor ve gölgeler bu tabanda birleştirilecek, V3 yumuşak geçiş korunacak. Bu henüz doğrulanmış neden veya uygulanmış sonuç değil. İlk renkler ve normal ölçek korunacak. Toplam 11 model / 32 tam çözünürlük yön; sonraki aşama savunma parçaları, ardından 12 kent planının kompozisyonu ve motor doğrulaması.
