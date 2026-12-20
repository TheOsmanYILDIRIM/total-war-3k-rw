# TW3K — Modüler asker ve ekipman üretim planı

Tarih: 2026-12-20. Durum: plan / referans araştırması; hazır mesh indirme, uyarlama ve üretim onayı bekliyor. Kampanya senaryosu veya mevcut oyun dengesi bu planla değiştirilmez.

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

Hazır kaynakların yaklaşık 30/41 parçayı karşılayabileceği önceki tahmindir; hiçbir hazır mesh indirilmiş, açılmış veya üretime kabul edilmiş sayılmaz. Fantastik/Ming zırhları, heykel taramaları ve yanlış kargı biçimleri elenir. Sade kıyafetler ve kartta ayırt edici kalkanlar gerektiğinde özgün modellenir. Lisans metni, yazar, kaynak URL ve değişiklik notu her alınan varlığa eşlenir; CC BY-SA türevlerine aynı lisansın gerektirdiği koşullar uygulanır.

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
