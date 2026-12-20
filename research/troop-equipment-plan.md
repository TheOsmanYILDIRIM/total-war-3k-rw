# TW3K — Modüler asker ve ekipman üretim planı

Tarih: 2026-12-20. Durum: 0 A.D. ekipman kütüphanesi V1 üretim adayı hazır; insan kıyafeti/zırhı, rig montajı ve birlik reçeteleri açık. Kampanya senaryosu veya mevcut oyun dengesi bu planla değiştirilmez.

## Kapsam ve kaynak verisi
- Wei roster: 65 benzersiz asker/kuşatma birimi (32 general hariç); 65 kart görseli ve liste istatistikleri. 37 ayrıntı sayfası doğrulandı, 28 erişilemedi. Başlık/binek kimlikleri doğrulanmadı.
- Game Atlas: 175 TW3K birlik kaydı, her kayda en az bir görsel; 234 ayrı indirilen görsel ve 25 resmi Total War paftası. Wei ile örtüşür; sayıların toplamı benzersiz birlik sayısı değildir. DLC/sürüm varyantları bulunur; MS 190 veya MS 200 başlangıç roster'ı olduğu iddia edilmez.
- Birim kimlikleri, istatistikler, doğrulama durumları, ortak ekipman ID'leri ve görsel URL'leri: `troop-reference-catalog.json`. Ham dosyalar özel Drive arşivlerinde; kamuya açık GitHub'da orijinal görseller veya model kaynakları dağıtılmaz.
- RMA: https://www.honga.net/totalwar/three_kingdoms/ ; Game Atlas: https://games.pilitsoglou.com/troops/?game=steam-813780 . Erişilemeyen TWC ve Honga toplu istekleri aşılmadı. DB ekipman ID eşitliği aynı istatistik profilini gösterir, aynı mesh kanıtı değildir. Eksik alanlar yokluk sayılmaz.

## 41 modüler parça — başlangıç bütçesi

| Aşama | ID | Kategori | Parçalar | Adet |
|---|---|---|---|---:|
| 1 | C01–02 | Temel kıyafet | Köylü, asker | 2 |
| 1 | A01–06 | Zırh | Kısmi deri, ağır deri, güçlendirilmiş deri, kısmi demir, tam demir, elit lamelli | 6 |
| 2 | H01–05 | Başlık | Kumaş bant, kumaş başlık, hafif miğfer, ağır miğfer, sorguçlu miğfer | 5 |
| 3 | W01–08 | Yakın silah | Jian, Dao, Zhanmajian, balta, mızrak, Ji, kısa Ji, Guandao/Gouliandao ailesi | 8 |
| 3 | R01–04 | Menzilli silah | Yay, uzun yay, arbalet, seri atışlı arbalet | 4 |
| 4 | S01–06 | Kalkan | Hasır, yuvarlak ahşap, oval, su kabağı biçimli, dikdörtgen, kule | 6 |
| 4 | X01–03 | Aksesuar | Kemer, kın, sadak | 3 |
| 5 | M01–04 | Süvari | At, eyer/koşum, hafif at zırhı, ağır at zırhı | 4 |
| 6 | E01–03 | Kuşatma | Mancınık, çoklu arbalet, Juggernaut | 3 |
| | | **Toplam** | | **41** |

ID'ler yalnız üretim planı etiketleridir; resmi oyun ID'leri değildir. 41, hedef kütüphane bütçesi; zorunlu yeni mesh sayısı değil. Birim kartına uymayan ortak silüet ayrılır, yalnız renk/ölçek farkı olan parçalar birleştirilir. Özellikle Guandao/Gouliandao ayrımı ve başlık/kalkan alt tipleri görsel doğrulama gerektirir. Bir ve iki elli mızrak, kısa/uzun silah varyantları aynı kaynak geometriden türetilebilir; farklı tutuş soketleri zorunlu.

## Önce hazır varlıkları değerlendir

| Kaynak | Görsel hedef | Ön karar |
|---|---|---|
| [0 A.D. Han China](https://github.com/0ADMods/han_china) / [GLB koleksiyonu](https://huggingface.co/datasets/rxr1/0ad-art-glb) | Ji, yay, arbalet, başlık, kalkan, at, koşum, kuşatma parçaları | Parça bazlı incele; düşük poligon/stil farkı nedeniyle komple asker ithal etme. CC BY-SA koşullarını her dosyada doğrula. |
| [Procedural Chinese Armor 9](https://sketchfab.com/3d-models/procedural-chinese-armor-9-2b603e15e9624367b69ae5bf64fedd84) | Heavy Ji, Protectors of Heaven, Northern Veteran Ji | Lamelli gövde/omuz/etek adayı; miğfer/yüz ve süsleme uyarlaması. CC BY iddiasını indirme anında doğrula. |
| [Jin Dynasty Warrior](https://sketchfab.com/3d-models/chinese-warrior-jin-dynasty-220-280-ad-c8b2395af47f4ba8a161e0c96fc940a0) | Hafif/orta zırh, Ji | Dönem ve silüet karşılaştırması gerekli; CC BY aday. |
| [Ancient Chinese Glaive](https://sketchfab.com/3d-models/ancient-chinese-decorative-glaive-74c31353a03244d29119d7c94935ff73) | Uzun saplı pala | Süslemeyi sadeleştir; kaynak lisansı ve gerçek bıçak silüetini doğrula. |
| [Chinese Sword Pack](https://vvaytoyek.itch.io/chinese-sword-pack-1-free) | Ek kılıç seçenekleri | CC0 aday; mevcut lider silahları öncelikli. |
| [0 A.D. Han Mangonel](https://commons.wikimedia.org/wiki/File:0_A.D._han_mangonel.stl) | Mancınık | Lisans, doku, hareketli parçalar ve ölçek kontrolü. |
| Mevcut lider kütüphanesi (Drive: WEAPON_TYPES_SOURCE ve Trust_of_God_SOURCE) | Jian, Dao, mızrak, renk varyantları | İlk tercih; özel kahraman süslerini standart askerlerde sadeleştir. |

Hazır kaynakların yaklaşık 30/41 parçayı karşılayabileceği önceki tahmindir; bu tahmin ilk araştırma aşamasına aittir; 0 A.D. V1 için güncel kanıtlar aşağıdadır. Fantastik/Ming zırhları, heykel taramaları ve yanlış kargı biçimleri elenir. Sade kıyafetler ve kartta ayırt edici kalkanlar gerektiğinde özgün modellenir. Lisans metni, yazar, kaynak URL ve değişiklik notu her alınan varlığa eşlenir; CC BY-SA türevlerine aynı lisansın gerektirdiği koşullar uygulanır.

## Uygulama ve doğrulama
1. Referans kartları ve resmi paftalarla hazır kaynak mesh'lerini Blender'da aynı ışık, ölçek ve 75° ortografik kamera altında karşılaştır; görünür silüet uyumu olmayanı ele.
2. Ortak insan gövdesi ve 163 kemikli MPFB rigini koru. Giysi/zırh katmanlarını vücuda oturt; maske nedeniyle kopuk baş/kol, bel penetrasyonu, uçan parçalar kabul edilmez. Özgün silah/sadak/kalkan tutuş noktaları tanımla. Faction farkları renk/doku varyantı; aynı mesh'i çoğaltma.
3. Önce milis pilotu: Sabre Militia, Ji Militia, Archer Militia; sonra ağır Ji ve ağır mızrak, ardından kalkanlı piyade ve süvari. Her yeni parça için gerçek Blender renderı, normal oyun ölçeği karşılaştırması ve kaynak dosya teslimi. Birim-variant reçeteleri ortak modülleri referanslar; istatistikler ayrı kaynak alanları olarak kalır.
4. Hazır animasyonları mevcut FBX retarget kütüphanesinden kullan (Human Melee/Throwing, TW3K_FBX_Retarget_Corrected_SOURCE). Yeni prosedürel animasyon üretimi öncelik değil. Kol/silah ve kumaş uyumu pozlarda ölçülür; önceki örneklerde kalan kesişmeler açık QA konusudur. Süvari hareketleri ve eksik animasyon türleri ayrıca edinilecek.
5. Onaylı modülleri tek kütüphanede, ayrı rigli/tekstürlü Blender kaynakları ve üretim reçeteleriyle sakla; sonra 75° kamera sprite üretimi, Rusted Warfare şablonları ve gerçek motor testi. Önizleme, gerçek motor testi veya nihai oyun entegrasyonu değildir.

## Arşivler
- `Wei Units - Total War- THREE KINGDOMS - Royal Military Academy.mht` — kullanıcının özgün MHT sayfası.
- `Wei_Asker_Ayrintilari.zip` — 65 görsel, 7 sınıf atlası, CSV/JSON, ortak ekipman tablosu, eksik sayfa listesi, çevrimdışı HTML.
- `TW3K_Troop_References.zip` — 175 katalog kaydı, 234 birlik görseli, 25 resmi pafta ve görsel atlaslar.
- `TW3K_Troop_Reference_Catalog.json` — GitHub'a taşınabilir, orijinal açıklama metni ve resim baytları içermeyen türetilmiş katalog; arşiv SHA-256'ları burada tutulur.


## 0 A.D. üretim adayı V1 — 2026-12-20

- Kaynak inceleme: [Osman Drive — 73 mesh ve 36 karşılaştırma](https://drive.google.com/file/d/1QaA9nV4mNoteKsLbxnQ7gh8JWTYPsJp8/view). Kaynak revizyonu `61a3b9507d974084e6badb88a0826bd89a6d5b8b`, Wildfire Games CC BY-SA 3.0.
- Üretim: [TW3K_0AD_Modular_Library_v1_SOURCE.zip](https://drive.google.com/file/d/1FyBUoMXcg_fWJjtVfuAmq4qRxgQwsvDF/view), 32.569.298 bayt, SHA-256 `307e0f14054dc4c8506753c617b7848537b4ef88e408684f2d614ea1a0bb3fa9` Drive metadata ile eşleşti.
- 27 Blender koleksiyon varlığı: 10 silah/varyant, 4 başlık, 5 kalkan, 3 aksesuar, 3 hayvan, 2 kuşatma aracı. Kısa Ji ve cirit kaynak mesh datablock'unu paylaşır; at zırhları ve fil platformu alt koleksiyonlardır. Bu sayı 41 ana modül bütçesinin tamamlandığı anlamına gelmez.
- Ji ucu, balta, miğfer sorgucu, kalkan silüet/dokuları, arbalet şarjörü, sadak, fil platformu ve iki kuşatma aracı uyarlandı. Atın yele/kuyruk/dizgin/eyer örtüsü ve alternatif zırhları tek 86 kemikli rigde; fil 79, kaplan 41 kemikli native rigde. Fil eyeri 81 yüzey örneğine göre oturtuldu.
- Blender 4.5.13 gerçek yeniden açma: 27/27 koleksiyon, bağlı kemik/mesh kontrolleri; seçili hayvan pozlarında gerçek vertex hareketi, MPFB başlık statik fit önizlemesi, 75° eş ölçekli render. Kaynak arşivi, üretim Python kodları, manifest, doğrulama JSON'ları ve görseller pakette. Oyun içi test ve tam animasyon/retarget yapılmadı.
- Açık: ağır fil zırhı ve at zırhının son görsel uyumu, insan el/kalkan/kemer montajı ve poz çakışmaları, Guandao/Gouliandao, üfleme borusu, Juggernaut, mevcut lider Jian/Dao aktarımı, MPFB kıyafet/zırh modülleri ve tam 175 birlik reçeteleri. Kuşatma geometrileri görsel üretim adaylarıdır; hareket uyumu ve mekanik işlev test edilmedi. Sonraki pilot: mevcut MPFB ve ekipmanlarla Sabre Militia, Ji Militia ve Archer Militia.


## Ortak MPFB asker pilotu V1 — 2026-12-20

- [Osman Drive: TW3K_Troop_Pilot_v1_SOURCE.zip](https://drive.google.com/file/d/1H2Bif7JICYnNxJJuLmIMvutLL2ragefV/view), 11.808.623 bayt; SHA-256 `1d4bce9a839e6af59bff8692d7e12e2a4ffcbf39903d84ffee3da110ba8a9a06` Drive metadata ile doğrulandı.
- Dört düzenlenebilir sahne: Sabre Militia, Ji Militia, Archer Militia, Heavy Ji Infantry. Ortak beden ve rig datablock'u; ayrı poz objeleri. Önceki liderin kesintisiz üst kıyafet, pantolon, bot, kemer ve yüzü yeniden kullanıldı; kaftan kısaltıldı. Deri yelek, lamelli gövde, omuz, etek zırhı ve kolçak ayrı modüllerdir. 0 A.D. ekipmanları kemik soketlerine bağlı.
- Blender 4.5.13 gerçek geri açma: dört sahnede kaynak beden vertex/topoloji/ağırlıkları ve 163 kemikli dinlenme iskeleti birebir; hatalı armature hedefi yok. Kıyafet seçili omurga hareketinde 58–64 mm azami vertex hareketi gösterdi. Ji avuçları statik ortak eksene oturtuldu; parmak-yüzey teması ve tüm animasyon çakışmaları henüz doğrulanmadı. Önizleme gerçek Blender Workbench renderı (ön ve yaklaşık 75° oyun kamerası), oyun testi değil.
- Pilot renkleri geçici sınıf paletidir. Kabile kıyafeti, kalan ekipmanlar ve tam 175 birlik reçetesi açık. Yeni animasyon üretilmedi. Önceki lider kaynakları değiştirilmedi. Sonraki adım: onaylanan görsel standardı düzenli kılıç, mızrak/kalkan, okçu ve arbalet sınıflarına çoğaltmak.


## Düzenli piyade V2 — 2026-12-20

- [Osman Drive: TW3K_Troop_Regular_v2_SOURCE.zip](https://drive.google.com/file/d/1VM25jfOo2_zg-KzpSNbkwXrJPHsB9zWx/view), 18.660.592 bayt, SHA-256 `c15c7142d320156c8099ec3b006b0ada71ce4023c92cbf7ece866775e044d7b2` Drive metadata ile eşleşti.
- Önceki dört sahne ve 10 yeni: Sabre Infantry, Jian Sword Guards, Ji Infantry, Spear Guards, Heavy Spear Guards, Archers, Crossbowmen, Heavy Crossbowmen, Repeating Crossbowmen, Heavy Repeating Crossbowmen. Ortak kıyafet ve zırh geometrileri, 0 A.D. V1 ekipmanları, önceki Liu Bei düz Jian bıçağı tekrar kullanıldı. Reçeteler ve geçici renkler ayrı; yeni bağımsız beden mesh'i yok.
- Blender gerçek yeniden açma: 14/14 sahne kaynak beden vertex/topoloji/ağırlık ve 163 kemikli dinlenme matrisi eşleşmesi; 36 ekipman koleksiyonu gerçek değerlendirilmiş mesh ve geçerli kemik bağlantısı. V1 ve V2 okçularında yay dünya merkezine düşme hatası V2 içinde düzeltildi; gerçek orta kesit sapı hizalaması sonrası avuç-yüzey en yakın mesafeleri 11–13 mm. Mızrak uçları yüzden uzaklaştırıldı. Dört arbalet sahnesinde iki avuç statik dipçik ekseninde; dinamik tutuş/penetrasyon kanıtı değil.
- 10 yeni birlik için ön ve 75° render, düzeltilmiş milis okçu önizlemesi, üretim betikleri ve doğrulama JSON'ları arşivde. Orijinal kartlar pakete eklenmedi; eksik detay ID'leri için görsel yaklaştırma. Tam animasyon/oyun testleri ve nihai faction paleti açık. Sonraki aşama: özel piyade (balta, kısa Ji, elit uzun silahlar) ve süvari montajı; ardından kabile ve tam birlik reçeteleri.


## Özel piyade ve süvari V3 — 2026-12-20

- [Osman Drive: TW3K_Troop_Special_v3_SOURCE.zip](https://drive.google.com/file/d/195qBZZqWmCfQgbDxh9U3kNEftnoL9sXn/view), 21.302.802 bayt, SHA-256 `a8fe8549c02d59229c410d290b4894087afd5d12b2b115c3a2880a085b748c33` Drive metadata ile eşleşti; 47 dosya ve ZIP içi checksum doğrulandı.
- 14 önceki sahne + 6 özel piyade: Axe Band, Qingzhou Assault Infantry, Zhanmajian Infantry, Azure Dragons, Protectors of Heaven, Imperial Gate Guards; 7 süvari: Mounted Sabre Militia, Mounted Lancer Militia, Mounted Archers, Sabre Cavalry, Tiger & Leopard Cavalry, Heavy Tiger & Leopard Cavalry, Heavy Cataphracts. Toplam 27 düzenlenebilir sahne.
- Aynı 163 kemikli MPFB beden/rig verisi ve 86 kemikli native at rig/mesh datablock'u. Zhanmajian mevcut Jian topolojisini koruyan tek ölçü uyarlaması; Gouliandao ortak özgün bıçak modülü. Elit zırh/başlık renkleri ve cataphract at malzemesi farklılaşır; gerçek TW3K kaynak mesh'i değildir. 0 A.D. kaynak lisansı ve manifest pakette.
- Blender 4.5.13 gerçek yeniden açma: 27/27 beden ve iskelet hash eşleşmesi, 69 koleksiyon ekipmanı geçerli kemik bağlantısı, yeni instance silah avuç-yüzey mesafesi 8,8–43,7 mm. Yedi süvari prop_rider kemik bağlantısı doğrulandı ve küçük at kök hareketinde binici 23,76 mm takip hareketi gösterdi. Başlık ve Zhanmajian kabza hizası hataları düzeltildi. Ön ve yaklaşık 75° gerçek Workbench renderları, üretim kodu ve doğrulama JSON'ları arşivde.
- Açık: dinamik parmak tutuş/çakışma ve gerçek animasyon/oyun testleri; kalan süvari türleri, kabile kıyafeti, hayvanlı birlikler, Juggernaut, üfleme borusu, tüm katalog için reçeteler. Önizleme kadrajında piyade ve süvari ölçekleri ayrı. Renkler ve bazı silüetler referans yaklaşımıdır; nihai faction paleti henüz belirlenmedi. Sonraki aşama: kalan ortak süvari varyantları ve kabile birlikleri, fil/kaplan montajları.


## Nanman ve ek süvari V4 — 2026-12-20

- [Osman Drive: TW3K_Troop_Nanman_v4_SOURCE.zip](https://drive.google.com/file/d/1BeUmfmjERqGSTBajCrQeIMjrf34LCRev/view), 23.338.195 bayt, SHA-256 `b6b81f07b729e21b6663fd0a461fca4bdb4051074015b008066d64839a94d365` Drive metadata ile eşleşti; 60 arşiv girdisi, ZIP ve dosya checksum doğrulaması başarılı.
- V3'ün 27 sahnesi + 7 süvari (Lance Cavalry, Cataphracts, Mounted Crossbows, Heavy Mounted Archers, Bandit Marauders, Qiang Hunters, Xianbei Horse Archers), 7 kabile piyadesi (Nanman Warriors, Nanman Spearmen, Nanman Slingers, Nanzhong Champions, Sanjiang Poison Darts, Sanjiang Poison Spears, Wuling Fighters), 5 hayvanlı birlik (Tiger Slingers, Tiger Warriors, Southern Elephants, Nanzhong Elephants, War Elephants). Toplam 46 sahne.
- Ortak kolsuz deri/bambu yelek ve kumaş etek varyantları; yeni ortak baş bandı, hasır sorguç ve görsel üfleme borusu. Yüksek Nanman kalkanı mevcut yuvarlak hasır kalkan ölçek varyantı. 14 süvari tek 86 kemikli at mesh/rig; 3 fil tek 79 kemikli, 2 kaplan tek 41 kemikli native mesh/rig datablock'u kullanır.
- Blender 4.5.13 gerçek yeniden açma: 46/46 beden ve 163 kemikli dinlenme rig hash eşleşmesi, 114 geçerli ekipman instance'ı. Yeni bilek instance'larında avuç-yüzey mesafesi 0,44–43,69 mm; 5 balta 10,64 mm. At/fil/kaplan değerlendirilmiş mesh yüksekliği 1,65/3,1496/1,02 m. 50 mm kök hareketinde 14 at ve 3 fil binicisi hayvanı takip etti, 2 kaplanın sahibi bağımsız kaldı. Fil bot-platform statik farkı 5,1 mm. 38 gerçek ön/75° render arşivde; ayrı kadraj, oyun testi değil.
- Açık: War Elephants tam plaka zırhı yerine yan deri/kumaş koruma panelleri kullanır; Cataphracts ortak zırh seti; bazı renk ve silüetler kart yaklaşımı, nihai faction paleti değil. Tam animasyon ve çakışma testleri, özel kalan ekipman (Juggernaut), diğer birlik/faction reçeteleri ve tüm 175 katalog girdisinin sistematik eşleştirmesi yapılmadı. Sonraki aşama: kalan ekipman ve birlik reçetelerini tamamlamak, aynı ortak mesh'ler üzerinden otomatik varyant üretimi.


## V4.1 — Zorunlu görsel teslim kapısı ve düzeltme

- [Osman Drive: TW3K_Troop_VisualQA_v4_1_SOURCE.zip](https://drive.google.com/file/d/1zRgxUnv-d-fuTjIdqaNXrlvS1AGdObqr/view), 38.428.951 bayt, SHA-256 `ff2d932c34b2d0c27d3e9c7575ebc15069f4a779cbae95c9e32084a0a8538ff5`, 217 arşiv girdisi ve iç checksum doğrulandı. V4 kaynakları korunur, devam için V4.1 kullan.
- Nanman 7 piyade ve 5 hayvanlı birlik üzerindeki gövde kıyafeti, etkin MPFB shape-key'leri ile değerlendirilmiş beden yüzeyine göre iki ortak mesh olarak yeniden oturtuldu. Boşta kalan yelek/askı ve ten-pantolon kesişmesi giderildi, kaynak beden/rig değişmedi. Üfleme borusu statik bekleme konumu düzeltildi. 5 menzilli süvaride sadak gerçek binici omurgasına yeniden bağlandı; War Elephants yan tekstil panelleri 19×13 yüzey örnekleriyle yeniden oturtuldu.
- 46 sahne, 114 ekipman instance'ı, 163 kemikli kaynak beden/rig eşliği gerçek Blender 4.5.13 yeniden açma testinde başarılı. 184 gerçek statik render ve 13 kontrol atlası gözle incelendi; değişen sahneler tekrar render edildi. Görsel QA JSON, kod, önce/sonra atlası, lisans ve packed Blender kaynak dosyası pakette. Bu kontrol tam animasyon, parmak teması, dinamik penetrasyon, oyun motoru veya nihai referans benzerliği onayı değildir.

**Bundan sonraki bütün model teslimleri için zorunlu:** Her yeni veya değişen modelin gerçek Blender sahnesinden ön, yan, arka ve 75° oyun kamerası renderlarını al; görüntüleri fiilen açıp tek tek incele. Beden, yüz, giysi, zırh, silah/kalkan tutuşu, başlık/sadak soketi, kopuk veya yüzen parçalar, kesişmeler, hayvan ölçeği, referans silüeti ve kamera kesilmesini kontrol et. Görsel hatayı düzelt, etkilenen bütün varyantları aynı açılardan yeniden render et ve tekrar incele. İncelenmeyen veya hatası kalan modeli tamamlandı olarak işaretleme. Rig/hash testi, render dosyası üretimi veya workflow başarısı tek başına görsel kabul değildir. Animasyon mevcutsa hareketli örneklerde ayrı görsel kontrol yap. Kalan gerçek eksiklikleri açıkça belirt.


## V5.1 — Savaş fili zırhı

- [Osman Drive: TW3K_Troop_ElephantArmor_v5_1_SOURCE.zip](https://drive.google.com/file/d/1W7WTrjjqB76km6DNWBLjp6sQ1sWtWbyU/view), 23.578.083 bayt; SHA-256 `ebfeacdd0ef61b7ee801facace610e09298b1b833e4d2e468c6943f7d7e51942` Drive metadata ile eşleşti. ZIP iç checksum ve yeniden açma doğrulandı. V4.1 korunur.
- War Elephants sahnesinde iki yanda 77'şer, alında 30 olmak üzere 184 ayrı lamel; şekillendirilmiş koyu kırmızı deri taban, bronz perçin ve kenar şeritleri. Kulak çevresindeki taşma beş açılı görsel kontrol sonrası düzeltildi. Kaynak fil, 79 kemikli rig, platform ve binici korunur. Alın ve gövde zırhı ilgili baş ve sırt kemiklerine bağlıdır.
- Gerçek Blender 4.5.13 yeniden açma: 46 insan sahnesi/114 ekipman bağlantısı, toplam 47 sahne. Yeni lamel vertex-yüzey mesafesi 47,8–86 mm; 0,1 radyan baş/sırt kemik hareketinde ölçülen zırh vertex hareketi 72,7/72,2 mm. Beş son render gözle incelendi. Tam animasyon ve dinamik penetrasyon testi yapılmadı. Zırh görsel olarak referans yaklaşımıdır, birebir orijinal mesh değildir.
- V5 Juggernaut sahnesi aynı pakette korunur, önceki stilize üretim adayıdır; nihai kabulü yapılmadı. Kalan özel silahlar ve katalog eşleştirmesi açıktır.
