# Total War 3K — mod kaynak düzeni

`mod-source/mod/` çalıştırılabilir normal modun düzenlenebilir kaynağıdır. `mod-source/test-overlay/` yalnız TEST farklarını taşır, ayrı bir varlık kopyası değildir.

- `units/cities/`, `units/resources/<kind>/`, `units/gates/`, `units/factions/`, `units/controllers/`: yerel kimlikler ve parametreler.
- `templates/base/`, `templates/types/`: ortak kalıtım ve tür kuralları.
- `templates/mechanics/`, `templates/districts/`, `templates/presentation/`: mekanik, ikincil bina ve görsel kodu.
- `assets/settlements/`, `assets/districts/`, `assets/factions/`, `assets/ui/`: yalnızca oyun görselleri.

RW'nin gerçek `copyFrom: ROOT:...` ve statik `@global` parametreleri kullanılır. Birim kimlikleri, etkin INI değerleri, bölüm sırası, görsel byte'ları ve harita aynı kalır. Bir şehrin ortak mekaniğini değiştirmek için 73 INI'yi düzenleme; ilgili template'i düzenle. Kaynak türlerine göre ortak mekanikleri paylaş. Test ve normal mod aynı ID'lere sahip olduğu için birlikte etkinleştirilmez.

## Paketleme

```sh
python research/organize_campaign.py dist --pack-source mod-source
```

Bu komut haritasız normal ve TEST rwmod üretir; mevcut haritayı tekrar indirmen gerekmez. Test paketi normal kaynak ve TEST overlay birleşimidir.

`Campaign/` eski görsel/harita/ekonomi derleyicilerinin uyumluluk girdisidir; yeni mod dağıtımının kaynağı değildir. İlk geçişte önceki doğrulanmış düz paketleri `research/organize_campaign.py` ile dönüştürdük; kalıtım sonrası bütün etkin değerler ve bölüm sırası karşılaştırıldı. Tarihsel derleyiciler ve eski doğrulama yolları silinmedi. Gelecekte runtime geliştirmelerini mod-source altında yap; tarihsel veri derleyicisi yeniden üretilecekse dönüşümü açıkça çalıştırıp değişiklikleri gözden geçir. CI gerçek RWX skirmish yüklemesini ve önceki oyuncu-girdi testlerini yeni paketle çalıştırır.

## HD etiket, seçim ve decal ekranları

Harita levhalarında 2× atlas dokusu, 1/2 decal ölçeği; 192 isim ve rakamlar Lato ile doğrudan 2× çizilir. Onaylı boyalı ikonlar hücre bazında yeniden örneklenir. Fiziksel harita ölçeği korunur. Seçim halkası gerçek görsel alfa kütlesinin %85 radyal kapsamasını mevcut seviyeye göre izler. Native tıklama yarıçapı RW 1.15'in statik radius sınırı nedeniyle başlangıç kademesine göre belirlenir; gelişimden sonra tam dinamik piksel maskesi değildir. Büyük seviyelerde görsel halka ve tıklama alanı farklı olabilir.

`templates/ui/` ortak görünmez attachment, kart, panel ve komut köprüsüdür. İlk ekran şehir inşasıdır: 7 kart (ayrı ana merkez ve 6 ortak ikincil yuva), kompakt 2×4 veya geniş 4×2 düzen. Kartlar sadece sahibi için decal olarak çizilir, native seçilebilir yardımcı birimdir; gerçek inşaat/iptal parent şehirdeki kanonik S04 emirleri üzerinden yürütülür. Fraksiyon başına bir açık ekran, kapatmada/capture'da attachment temizliği. Dünya koordinatlı panel, ekran sabit HUD değildir. Diğer ekranlar henüz tasarlanmadı; Android fiziksel dokunma, performans ve çok oyunculu cihaz doğrulaması açık. Native action fallback korunur. TEST overlay yalnız ilave INI alanları/section ve include ekleme işaretleri içerir; paketleyici onları normal kaynağa birleştirir. `@insertCopyFromBefore` bir paketleme işaretidir, motor INI'sine yazılmaz.

## Ortak inşaat yuvaları (2019 kuralı)

Şehir merkezi ayrı; kapasite kademeye göre 0,1,2,2,3,4,4,5,6,6,6. Boş yuvadan uygun zincir seçilir, mevcut zincir başka yuvaya tekrar kurulamaz; dolu yuvada yükseltme veya yıkım. Kaynak: https://gameplay.tips/guides/4232-total-war-three-kingdoms.html ve https://wiki.twcenter.net/index.php?title=Building_Chains_(TW3K), kapasite sayıları mevcut S04 ana bina kataloğundan. Mevcut 5 zincir geçerlidir; yeni bina aileleri eklenene dek altıncı yuva boş kalabilir. `districtSlot_<kind>` kalıcı yerleşim, `districtPendingSlot` rezervasyon. Ekonomi halen gerçek zincir seviyelerinden hesaplanır; slot UI inşaat fiyat/süre/reform/commandery koşullarını değiştirmez. Native fallback ilk boş yuvayı seçer. Yıkım bir tur aynı proje kilidini kullanır; doğrulanmamış yıkım iadesi şimdilik modellenmedi. İptal kaydedilmiş maliyeti iade eder. TEST max tüm mevcut zincirleri farklı yuvalara yerleştirir. İnşa seçenekleri seçilen decal yuvasının native eylem menüsünde; ayrı tam decal seçim kataloğu henüz yok.

## Yükleme derleyicisi

Güncel Han kaynakları için standart `--pack-source` paketlemesi ortak görsel kodu yerleşim türüne göre derler; 45 sayı decal'ini 15'e, 90 slot işleyicisini 15'e indirir ve sabit gelişim ifadelerini sadeleştirir. Kanonik template'ler, 192 harita kimliği, harita, texture'lar, kontrolcü ve ekonomi verileri değiştirilmez. `--no-load-optimize` yalnız eski/karşılaştırma paketi üretmek içindir. Mevcut çalışan modlara `python research/settlement_modules/han_optimize_load.py /path/to/mod.rwmod` ile çevrimdışı yedekli patch uygulanabilir. Android onarımındaki kontrolcü içeriğine dokunmaz.

### Ortak template zincirleri
Paketleyici, aynı sıralı `copyFrom` listesini kullanan yerleşimlerin çağrılarını `templates/types/compiled_bundle_<kind>.template` altında birleştirir. 18 tekrar eden zincir, 193 ünite tanımında 386 doğrudan çağrıyı 193'e indirir. Her bundle önceki sıralı çağrıları aynen içerir. 227 ünite tanımının tüm etkin bölüm/anahtar/değer sırası ve kalıtım derinliği karşılaştırılır; en uzun zincir 3'ten 4'e çıkar (motor sınırı 10). Tek kullanımlı çağrılar gereksiz bundle oluşturmaz. Bu kaynak düzeni optimizasyonudur; motorun her üniteyi ayrı parse etmesini engellemez. Daha önce optimize edilmiş arşivlere aynı script yalnız bu ek dönüşümü uygular.

### Tur iş yükü derleyicisi
Kanonik kaynak korunur. Paket derleyicisi fraksiyon vergi/tarım/kamu düzeni/yolsuzluk katsayılarını hazır olma emrinde bir kez hazırlar (eski kayıtlar için çözüm evresinde fallback); 119 kaynak yerleşimi ana şehrini snapshot başına 13 yerine bir kez arar. 73 şehirde 19, 119 kaynakta 9 otomatik tur kontrolü tek dispatcher'a iner; önceki etkin action sırası korunur ve gıda beklerken gereksiz dispatch yapılmaz. Sabit sıfır seviye slot fiyatları derleme sırasında sadeleştirilir. Yolsuzluk hazır olma anındaki sahiplik sayısının snapshot'ıdır; ileride hazır fraksiyonda canlı ele geçirme eklenirse cache geçersizleştirilmelidir. Yerel üretim/yuvarlama ve tüm mevcut ünite kimlikleri korunur. Android onarım kontrolcüsü ve texture'lar değişmez. Native RWX 1.2.1 regresyonu 50487745586 geçti: TEST boşta CPU %58, sekiz turn toplam CPU %14,8 azaldı; açılış süresi son koşuda arttı, Android FPS henüz ölçülmedi. Mevcut slot kartları yalnız panel açıkken oluşur; tek kart türüne dönüştürülmedi.
