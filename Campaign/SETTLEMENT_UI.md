# S02 native settlement UI pilot

2019 commandery reference: https://gameplay.tips/guides/4232-total-war-three-kingdoms.html ; the map metadata used for named unit variants is the later 201-record V47 source (`research/settlement_types_v47.json`, `research/settlements_v47.json`), not a claim about vanilla 2019 ownership. In the original, selecting any settlement opens its commandery; its capital and resource counties have independent ownership, the capital has expandable construction slots, and county buildings follow a resource chain. The original also shows local garrison, public order, income, population, construction and ownership indicators. Native RW 1.15 currently provides a selected-unit action panel; no custom commandery-wide panel or original garrison simulation has been verified.

192 named capital/resource unit variants bind the existing map region IDs to native unit names `tw3k_campaign_<region_id>`. All inherit the existing S02 turn-gated pilot. No TMX, ownership, topology controller, startpos data or economy rates were changed. A named unit is not yet spawned on the campaign map. The final controller expected city count, starting teams and placement must be configured together. 9 gate passes are deliberately not city units until their mechanics are defined: 3k_dlc06_gu_pass, 3k_dlc06_hangu_pass, 3k_dlc06_hulao_pass, 3k_dlc06_jiameng_pass, 3k_dlc06_kui_pass, 3k_dlc06_qi_pass, 3k_dlc06_san_pass, 3k_dlc06_tong_pass, 3k_dlc06_wu_pass. Source type counts: {"gate_pass":9,"iron":9,"copper":6,"lumber":16,"city":73,"farms":25,"spice":3,"tools":8,"livestock":11,"fish":8,"jade":2,"trade_port":9,"craftsmen_armour":2,"tea":3,"salt":6,"horses":4,"silk":3,"temple":1,"craftsmen_weapon":2,"craftsmen_mounts":1}.

UI: owner-tinted static badge (capital and resource), original tiny generated PNGs, local treasury, population, food, pilot development, reserved order state, existing development/cancel orders. Badge appearance, team recolouring, inheritance/rendering, actual menu layout and Android performance are NOT_RUN. S02 development count is not the original 10-tier city level. Existing turn/order tests cannot certify this new UI. Missing: commandery-wide linked panel, individual named resource icons, construction slots/building chains, real income/food/public order/support, garrison/raise army, siege and capture/rebinding, actual map spawn and engine/client validation. No unsupported mechanic values or original proprietary UI art were added.


## Şehir / Commandery arayüzü geliştirme planı — 2026-12-15

**Durum: plan, uygulama ve görsel onay bekliyor.** Ana plan: [DEVELOPMENT_PLAN.md](../DEVELOPMENT_PLAN.md), S02 (şehir kimliği), S03 (ekonomi), S04 (binalar), S07 (kuşatma), S11 (karakter/yönetici), S12 (reform), S15 (kampanya UI). Hedef orijinal **Total War: Three Kingdoms 2019 temel oyun** görsel dili ve işlevleri; hedef motor orijinal **Rusted Warfare 1.15 Android**, RWX yalnız hızlı görsel/teknik önizleme aracı. Kullanıcı kararı: şehir arayüzü decal ağırlıklı, mobil uyumluluk öncelikli. Harita/terrain veya mevcut ekonomi mekanikleri bu plan kaydıyla değiştirilmez.

### A. Kaynak ve görsel referans kataloğu

Bağlantılar 2026-12-15 araştırmasında tekrar arandı; görsel varlıklar burada yeniden dağıtılmaz. Kaynak kodları ve URL'ler sonraki ajan tarafından yeniden açılarak incelenmeli. 2019 rehberleri mekanik başlangıç referansıdır; sonraki DLC/veri sürümleri karıştırılmamalı. Kaynakların anlattığı mekanik ile önerilen RW yerleşimi ayrı tutulur.

| ID | Kaynak ve erişim | Kullanım / kanıt sınırı |
|---|---|---|
| M01 | [Gameplay.tips — Commandery Guide, 24 Mayıs 2019](https://gameplay.tips/guides/4232-total-war-three-kingdoms.html) | Commandery/county, sahiplik, bina/slot, kategori renkleri, garrison, vergi ve gelir. Metin yeniden açıldı. |
| M02 | [Gamepressure — Developing commanderies, 30 Mayıs 2019](https://www.gamepressure.com/total-war-three-kingdoms/developing-commanderies-districts/zcc450) | Şehir seviyesi ve slot ilişkisi, kamu düzeni ve yolsuzluk; makalede iki ekran görseli listeleniyor. Doğrudan JPG açma denemesi başarısız; V07/V08. |
| M03 | [Feral Interactive — resmi kullanım kılavuzu](https://www.feralinteractive.com/en/manuals/threekingdomstw/1.0/steam/) | Kampanya kontrolleri, panel kısayolları, F1 yardım katmanı, Wu Xing; ayrıntılı şehir panel yerleşimi için tek başına yeterli değil. |
| M04 | [TWC Wiki — Building Chains (TW3K)](https://wiki.twcenter.net/index.php?title=Building_Chains_(TW3K)) | Settlement Administration 10 kademesi, ana bina aileleri, kaynak zincirleri, dallanma; wiki eksik olabilir. |
| M05 | [Total War Wiki — Building](https://totalwar.fandom.com/wiki/Building_(Total_War:_Three_Kingdoms)) | Bina zincirleri ve 1–6 slot; nüfusla ek inşaat kapasitesi gibi olası sürüm farkları var, 2019 başlangıç kuralı ayrıca teyit edilmeli. |
| M06 | [Steam — Advanced Tips and Tricks, 2019](https://steamcommunity.com/sharedfiles/filedetails/?id=1764136182) | İptal X, hızlandırma para ikonu, vergi muafiyeti, bonus/debuff alanı. Sayısal formüller doğrulanmış veri değildir. |
| M07 | [Gamepur — Administrators, 16 Mayıs 2019](https://www.gamepur.com/guides/total-war-three-kingdoms-benefits-of-profit-administrators) | Administrator düğmesinin Assignments üstünde olması, karakter listesi ve bonus karşılaştırma. |
| M08 | [Total War Wiki — Assignments](https://totalwar.fandom.com/wiki/Assignments_(Total_War:_Three_Kingdoms)) ve [Gamepur — Assignments](https://www.gamepur.com/guides/total-war-three-kingdoms-how-to-issue-assignments) | Geçici görevler ve kontrol koşulları; kesin süre/etki orijinal veriyle teyit edilecek. |
| M09 | [Royal Military Academy — Building data örneği](https://www.honga.net/totalwar/three_kingdoms/building.php?b=3k_district_government_administration_3&f=3k_main_faction_taishan&l=en&v=three_kingdoms) | Bina kimlikleri, etkiler, maliyet ve önkoşul araştırma adayı; sürüm ve fraksiyon filtresi kontrol edilmeden kanonik değer sayılmaz. |
| M10 | [2019 Commandery rehberi — özgün Reddit yazısı](https://www.reddit.com/r/totalwar/comments/bu6sp8/) | M01 ile örtüşen topluluk rehberi; bağımsız doğrulama olarak çift sayılmaz. |
| V01 | [QuiPhan — rehber sayfası](https://phanvanqui.github.io/total-war-three-kingdoms-guide/) · [3k2.jpg](https://phanvanqui.github.io/assets/images/3k2.jpg) | Arama önizlemesi görüldü: şehir üstü açık isim levhası, portre, sancak, durum simgeleri, alt mürekkep paneli, renkli kademe daireleri, Raise Army. |
| V02 | [Bahamut, Haziran 2019 — bina ağacı](https://forum.gamer.com.tw/C.php?bsn=4236&snA=12556) · [JPG](https://truth.bahamut.com.tw/s01/201906/571c615a33070f86537d2160371d5a72.JPG) | Arama önizlemesi görüldü: şehir merkezi ağacı, koyu mürekkep arka plan, dairesel mimari çizimler, kategori/ kaynak ikonları. |
| V03 | [GamerSky, Temmuz 2019 — ticari/askerî binalar](https://www.gamersky.com/handbook/201907/1199059_4.shtml) · [JPG](https://img1.gamersky.com/image2019/07/20190702_syj_380_10/image012_S.jpg) | Arama önizlemesi görüldü: Inn zinciri, dallar, mavi kademe işaretleri. |
| V04 | [9game — şehir sistemi](https://www.9game.cn/news/8303270.html) · [2019 görseli](https://image.9game.cn/2019/5/23/79526651.jpg) | Arama önizlemesi görüldü: yerleşim levhası, panel bölgeleri; sonradan eklenmiş kırmızı açıklamalar oyun UI'si değildir. |
| V05 | [Steam — Advanced Legendary Speed-Running Guide](https://steamcommunity.com/sharedfiles/filedetails/?id=2414275203) · [Military Infrastructure ekranı](https://images.steamusercontent.com/ugc/1764820188864216606/DC176735632A4F6C8CC30403B9849E250CC4A219/) | Arama önizlemesi görüldü: kilitli kırmızı askerî bina ağacı. Sonraki sürüm olabilir; yalnız görsel karşılaştırma. |
| V06 | [Gamepressure — Overpopulation](https://www.gamepressure.com/total-war-three-kingdoms/overpopulation-how-to-deal-with-it/z1c47c) · [JPG](https://www.gamepressure.com/total-war-three-kingdoms/gfx/word/5531796.jpg) | Arama önizlemesi görüldü: Settlement Administration ağacı, kategori ikonları, koyu doku. |
| V07 | [Gamepressure — bina geliştirme ekranı](https://www.gamepressure.com/total-war-three-kingdoms/gfx/word/113989984.jpg) | M02 sayfasından elde edildi; doğrudan görüntü erişilemedi. |
| V08 | [Gamepressure — kamu düzeni/yolsuzluk ekranı](https://www.gamepressure.com/total-war-three-kingdoms/gfx/word/113990000.jpg) | M02 sayfasından elde edildi; doğrudan görüntü erişilemedi. |
| V09 | [Total War Wiki — Building imagery](https://totalwar.fandom.com/wiki/Category:Building_imagery_(Total_War:_Three_Kingdoms)) | Arama sonucu bina görselleri dizinini gösterdi; her dosya ayrı incelenecek. Özgün oyun grafikleri referans, dağıtım hakkı varsayılmaz. |
| V10 | [Commandery Overview — video](https://www.youtube.com/watch?v=S2ZcOb1wL1I) | Arama sonucu bulunan rehber; video kareleri bu oturumda izlenmedi. Açık iş: ilgili sahneleri izleyip zaman damgalarını kaydetmek. |
| V11 | [Flatsun — bina inşası ve yükseltme](https://flatsun.tistory.com/402) | Arama önizlemesinde Raise Army, yerleşim şeritleri, kaynak yerleşimi ve bina kartları görüldü; geçici CDN URL'si yerine makale bağlantısı tutuldu. |

Önceki sohbetin geçici resim CDN bağlantıları özgün yayıncılarıyla kesin eşleştirilemedi; bunlar yerine yukarıdaki yeniden bulunan izlenebilir görsel referanslar kullanılır. Bir görseli referans olarak görmüş olmak dosyanın oyunda kopyalanmasına izin vermez.

### B. Menü envanteri ve yerleşim sözleşmesi

Orijinalde kaynak yerleşimi seçilse bile ortak Commandery paneli açılır. Ana şehir ve bağlı yerleşimler ayrı sahip olabilir. Sahiplik ve düzen kesin veriyle yönetilmeli. V01/V04/V11 görsel örnekleri temel yerleşim referansı; aşağıdaki RW düzeni mobil uyarlama önerisidir. Görselde görünmeyen butonların tam piksel konumu henüz kesinleştirilmedi.

| ID | Öğe | Orijinal / referans | RW önerisi ve veri |
|---|---|---|---|
| C01 | Harita yerleşim levhası | Şehir üstü açık isim şeridi, portre/sancak/durum (V01,V04,V11) | Dünya decal; yerleşim adı, owner, tür, tier; seçime göre vurgu. |
| C02 | Commandery ana paneli | Alt kenarda mürekkep doku, ana şehir ve county grupları (V01,V11,M01) | Seçili yere bağlı tek katmanlı zemin ve yeniden kullanılan alt decal bileşenleri; dar ekranda sayfalama. |
| C03 | Ekonomi ve nüfus | Sol bilgi alanı (M01,M02,M06) | Net gelir, üç gelir türü, nüfus/kapasite, yiyecek, rezerv, kamu düzeni, yolsuzluk, faction support; alt detay kartı. |
| C04 | Yönetici | Assignments üstündeki dairesel düğme (M07) | Karakter portresi, boş/dolu yuva, atanabilir kişiler ve etkiler. S11 bağımlı. |
| C05 | Görevlendirmeler | Yönetici düğmesiyle aynı yerel grup (M07,M08) | Aktif görevler, süre, karakter, uygunluk; seçim/iptal, S11. |
| C06 | Vergi muafiyeti ve yerel bonuslar | Sol alt kutucuk ve etki ikonları (M06) | Aç/kapat, etkilerin açıklaması, yalnız yetkili sahip. |
| C07 | Ana şehir ve bina slotları | Şehir merkezi ilk slot; ek binalar yanında (M01,V01,V11) | Settlement Administration dairesi, mevcut/boş/kilitli slotlar, tier, seçili kart. Slot sayısı 2019 verisine bağlı. |
| C08 | Bağlı yerleşimler | Aynı panelde ayrı sütunlar, kaynak adı ve sahibi (M01,V01,V11) | Her county tek kaynak zinciri; farklı sahip görseli ve izin denetimi; kaydırma yerine mobil sayfalama. |
| C09 | Raise Army | Yerleşim sütunu üstünde (V01,V11) | General/retinue/ordu kurma giriş düğmesi, S05/S11; başlangıçta kilitli/placeholder değil, yalnız uygulanınca aktif. |
| C10 | Garnizon | Bina slotu solundaki yeşil ikon (M01) | Birlik kartları, güç/yenilenme, bağlı savunma; S05/S07. |
| C11 | İnşa seçimi | Boş slot üzerinden açılan kategori listesi (M01) | Beş kategori, bina illüstrasyonu, fiyat, tur, önkoşul, aktif etkiler. Dokunma ile aç/kapat. |
| C12 | Yükseltme/dönüşüm/yıkım | Mevcut bina kartı üzerinden (M01,M06,V11) | Geçerli emirler, maliyet/iade, süre, kilit nedeni, iptal. |
| C13 | Bina ağacı | Ayrı geniş koyu panel, solda aile listesi, bağlı daireler (V02,V03,V05,V06) | Sayfalı dünya paneli; düğümler, mevcut/seçili/uygun/kilitli, reform ve kaynak şartları. |
| C14 | İnşaat ilerlemesi ve hızlandırma | Bina kartında süre, X ve para ikonu (M01,M06) | Tur sayacı/ilerleme, iptal, hızlandırma sadece ekonomi kuralı doğrulanınca. |
| C15 | Ayrıntılı kart / tooltip | Hover veya sağ tıklama ile açıklama (M01,M03) | Mobil dokunmayla ayrı detay görünümü; metin ve simgeyle bonus, maliyet, gereksinim. |
| C16 | Kuşatma ve hasar durumu | Ayrıntılı orijinal ekran henüz referansla eşleştirilmedi | Garnizon/hasar/onarım/kuşatma uyarısı; S07, ayrı araştırma ve onay. |

### C. Görsel üretim listesi (UI-01…UI-12)

| Atlas | Üretim | İçerik ve referans |
|---|---|---|
| UI-01 | GPT Image | Koyu kömür tonlu siyah mürekkep/yıpranmış kâğıt panel dokusu, üst/alt geçiş, köşe ve ince bezeme. V01,V02,V03,V06. |
| UI-02 | Kod | Açık isim levhası, slot çerçevesi, kenar ve seçili/kapalı durum; portre ve sancak ayrı yuva. V01,V04,V11. |
| UI-03 | GPT Image + kod | Özgün tarihsel sancak/arma sembolleri; kodla takım rengi, boyut, kontrast; kesin faction eşlemesi veriyle. |
| UI-04 | Kod | Hazine/gelir, nüfus, tahıl, rezerv, kamu düzeni, yolsuzluk, destek, prestij ve gelir türü simgeleri. |
| UI-05 | Kod | Yönetici, görevlendirme, vergi, garnizon, ordu kurma, kuşatma ve uyarı simgeleri; gerekirse sanatsal motif referansı. |
| UI-06 | Kod | Wu Xing kategori rozetleri; tarım yeşil, askerî kırmızı, yönetim sarı/altın, sanayi gri/mor, eğitim/ticaret mavi; şehir merkezi beyaz. M01,M04,V02,V06. |
| UI-07 | GPT Image | Şehir merkezi 10 kademe, aynı açı/ölçek/aydınlatma; V02,V06. Kademe sayısı M04; net kademe adları ve özellikler veriyle. |
| UI-08 | GPT Image | Ana şehir bina aileleri ve gerekli dal/kademeler. V03,V05,V09. İlk ailelerden sonra onay; tüm dalları aynı binanın rastgele varyantı sayma. |
| UI-09 | GPT Image | Bağlı kaynak yerleşimi mimari illüstrasyonları; mevcut tür metadatasına bağlı. V01,V11,V09. |
| UI-10 | GPT Image + kod | Garnizon/birlik illüstrasyonları, çerçeve, sayı, güç/yenilenme. S05/S07 ve orijinal birlik kataloğu. |
| UI-11 | GPT Image | Yönetici/karakter portreleri; karakter kimliği ve mevcut portre varlıkları kontrol edilmeden üretme. S11. |
| UI-12 | Kod | Seviye numaraları, kilit, reform, kaynak şartı, artı/eksi, seçim halkası, ilerleme, X/geri/ileri/para işareti, bağlantı çizgileri. |

Görsel dil: mat siyah mürekkep zemin; krem/beyaz isim şeridi ve metin; Wu Xing rengi az ama güçlü vurgu; dairesel, aynı izometrik açıda, küçük boyutta okunur mimari minyatürler. Mobil için mikro detay yerine silüet/kontrast. Bu bir sanatsal hedef, tam orijinal piksel kopyası değil. GPT Image sadece özgün sabit sanatsal varlık; dinamik rakamlar/etiketler, state, etkileşim, düzen, çerçeveler ve yeniden boyutlandırma kodla. Atlas hücreleri ve çözünürlük pilot ekranı görülünce kesinleştirilecek. Her asset için id, kaynak/ref, üretim yöntemi, onay, sürüm, boyut ve kullanım yeri kaydı tutulur.

### D. Motor mimarisi ve mevcut kanıt

- Mevcut şehir birimleri ve `capital.template` korunur. Komutanlık ilişkisi `research/settlement_types_v47.json` ile bağlanır; 2019 başlangıç sahipliği için ayrı `research/campaign-startpos-2019.json` kullanılır, eksik sahiplik tahminle doldurulmaz. Şehir paneli simülasyonun otoritesi değil, yalnız görünüm ve emir girişidir.
- RW 1.15 modlama kaynağı: `skills://plugins/rw-modding-toolkit/rusted-warfare-modding/skill.md`, `references/unit-modding-reference.xlsx`, `references/by-section/1.15/decal_name.json`, `action_NAME.json`, `core.json`, `global_resource_NAME.json`; ayrıca `references/test-evidence-policy.md`. İlgili anahtarlar sürüm bazlı tekrar kontrol edilir. Orijinal olmayan RWX eklentileri kullanılmaz.
- Decal `beforeUI` dünya koordinatına bağlıdır. Ekrana sabit decal, kamera takibi, bağımsız piksel konumu, doğrudan decal touch olayı kanıtlanmadı. İlk sürüm şehir bağlı; kamera ve zoom ile kullanılabilirlik ölçülecek. Native action ile hedef modu + `thisActionTarget` koordinat bölgeleri araştırma seçeneği, doğrudan dokunma değildir. Kritik emir için native action fallback korunur.
- [RWX decal prototipi ve kanıt](https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/actions/runs/49496099339), commit `405dcb750bcc3939c0660b9884c4bbb52fa5f448`: 19/19 piksel kontrolü, sayfa/decal görünümü ve hedef koordinat koşulları; gerçek Android dokunma veya orijinal oyun doğrulaması değil.
- [RWX üst HUD prototipi](https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/actions/runs/49497141015), commit `d7851fe963d755fb8d79b07d29fdfba0484dc302`: 27/27, masaüstü çizici. Kullanıcı ilk HUD'ı mobilde göremedi. Yatay kaynak dizimi/stackHorizontal, yazı rengi, serbest panel yerleşimi ve mobil ekran sabit decal doğrulanmadı.
- [Mobil V2 tanı modu](https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/actions/runs/49498024568), commit `d1ba69b6ab2be7530da12ee3f6ad7509e0eaaccf`, [prototip kaynakları](https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/tree/test/rwx-hud-visual/research/hud_probe). Kullanıcının 2026-12-15 11:35 ekran görüntüsünde A metni 190, B 24px simgesi 26, C 90×30 geniş simgesi 2, native action iconImage ve iconExtraImage görünür. Bu kullanıcı gözlemi yalnız söz konusu cihaz/test görünümü için kanıt; kesin motor build bilgisi ve çoklu ekran testi kaydedilmedi. Bu ekranda yeşil varsayılan metin, sağ native panel ve dikey kaynak sırası görülüyor. HUD tasarımının tamamı mobilde onaylanmış değil.
- Performans: ortak atlas/görsel tekrar kullanımı; yalnız seçili komutanlıkta büyük panel; ağır per-unit tarama, her kare simülasyon güncellemesi, gizli yığın birimlerinden kaçın. Değişiklikler emir/tur olaylarıyla güncellensin. Multiplayer emirleri native senkronize eylem üzerinden, yerel görsel durum simülasyondan ayrılır. Gerçek cihaz frame-time ve bellek ölçümü yapılmadan performans iddiası yok.

### E. Uygulama sırası ve kabul kapıları

- [ ] 01. UI-01/02 ortak görsel dil: V01–V06 referanslarından özgün panel, isim şeridi, boş slot; gerçek harita örneğinde 2–3 boyut kıyasla, kullanıcı görsel onayı.
- [ ] 02. C01/C02: ana şehir + iki farklı kaynak county pilotu. Herhangi biri seçildiğinde aynı komutanlık görünümü, farklı sahipler doğru, seçim kalkınca panel kapanır. Mobil portre/yatay ekran, pan/zoom, panel kenarı/harita dokunma çakışması.
- [ ] 03. UI-04/05/06/12: nüfus/ekonomi/durum ikonları; dinamik metin ve bilgiler C03/C06. İzinler, negatif/0/büyük sayı ve farklı diller. Kaynakları henüz olmayan simülasyon verisi gibi gösterme.
- [ ] 04. UI-07/08/09, C07/C08/C11/C12/C13/C14/C15: örnek şehir merkezi, tarım/askerî/sanayi/eğitim/yönetim aileleri, tek county zinciri; sonra tam katalog. Maliyet, tur, rezervasyon/iptal/yükseltme, reform/kaynak koşulları S03/S04/S12 ile bağla. İlk sayfada kullanıcının onayladığı gerçek görsel ölçeği koru.
- [ ] 05. UI-10/11, C04/C05/C09/C10/C16: ordu/karakter/garnizon/kuşatma alt sistemleri hazır oldukça bağla. V10 ve özgün 2019 oyun görüntülerinden eksik menülerin yerleşimini teyit et.
- [ ] 06. Kabul: RWX hızlı çizim; orijinal RW 1.15 Android gerçek import/yükleme/etkileşim, ekran yönü ve ölçek kontrolü, yanlış hedef ve düşman sahipliği negatif testleri, tur geçişi ve save/load, multiplayer senkronizasyonu, FPS/bellek karşılaştırması. Onaylanan görseller ve ölçümler kalıcı bağlantı/commit ile kaydedilir. Ana moda ancak onay ve gerçek motor kapısı sağlanınca aktarılır.

**Sonraki iş:** UI-01/02 görsel pilotu ve C01/C02 yerleşim denemesi. Diğer şehir menülerinin tamamı bu planın kapsamındadır; şu an yapılmış sayılmaz.


## F. Şehir paneli uygulaması v1 — 2026-12-15

- Kullanıcı orijinal mobil oyunda attachment kartı testinin başarılı olduğunu bildirdi ve asıl sistemin kodlanmasını istedi. Kanıt: [RWX attachment testi](https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/actions/runs/49506393369), kullanıcı Android gözlemi; yeni şehir entegrasyonunun cihaz testi değildir.
- [İlk gerçek uygulama, izole dal](https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/tree/test/rwx-hud-visual/Campaign), üretim kodu commit `3446e22edcbd08b593a5617637462ca6807d2b9a`, doğrulanmış test HEAD `bdc4b5af229b0e1018c4ad3bd84df760c18559c1`. Suiyang ve Chengdu mevcut capital.template üzerinden city_panel.template kullanır. Dört bağımsız seçilebilir kart: merkez, tahıl, pazar, kışla. Dikey 2×2, yatay 4×1 manuel açılır. Panel başına dört attachment yalnız açıldığında oluşturulur; kapatınca silinir. Çizim katmanları, ortak 64×64 özgün sanat atlası, seçim ve seviyeler ayrı. Kartlar şehir ana birimine mesaj gönderir; yalnız şehirdeki gerçek S02 hazinesi, rezervasyon, revision ve tur şartları işlenir. Bağlı county listesi kaynak metadata; sahiplik/navigasyon henüz yok. Ana harita değişmedi.
- [RWX doğrulama, CI 49509339780](https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/actions/runs/49509339780): CITY_UI_CANDIDATE_PASS. Yükleme, iki düzen, koordinat seçimi, tekrar açmada çoğalma olmaması, 10 yerel hazine rezervasyonu, ikinci emir reddi, iptal iadesi, ready kilidi, koşul değerlendirmesiyle tur sonu tek seviye artışı, tekrar uygulama reddi, panel kapanışında kartların silinmesi ve rezervasyonun korunması gözlendi. Harness başlangıçta gerçek controller/faction referanslarını ve S02 fixture değerlerini kurar; normal harita başlangıcı, tam tick/çok oyunculu turn protokolü, save/load ve Android yeni entegrasyon testi değildir. İlk hata test harness'ında customTarget alan eşlemesiydi; ikinci çalışma Maven 429, üçüncü checksum kontrollü alternatif kaynakla başarılı. Test paketi SHA256 `7d96142d0f28b67334fd67b50c0205320b0bb96f33832962394d558c08f8f3d0` ([kanıt paketi](https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/actions/runs/49509339780/artifacts/16862844907)).
- Bu sürüm ilk üretim adayıdır, tamamlanmış 3K arayüzü değildir. S02 örnek değerler ve tek turda tek emir korunur; gerçek 2019 bina fiyat/süre/kademe/etki/slot kataloğu henüz çıkarılmadı. Yönetici, garnizon, kamu düzeni, gerçek bağlı yerleşim geçişi, sanatsal mürekkep katmanları, otomatik panel seçimi/ekran yönü, yakınlaştırma sınırı, farklı şehirler aynı anda açıldığında çakışma ve takım/çok oyunculu testleri açık. Sadece bu iki şehir için yeni panel var; kalan şehirlere yayılım ve main entegrasyonu yeni cihaz doğrulaması sonrasında. Sonraki iş: gerçek 2019 bina verisinin kaynakla doğrulanması, menü C01/C02 ve C07/C08'in tamamlanması.


## G. C01 harita isim levhaları — 2026-12-15

Kullanıcı özgün GPT Image atlası ve dikey/yatay kodla hazırlanmış harita önizlemelerini onayladı. Bu aday, 192 V47 isimli şehir/kaynak birimine ve 3 pilot birime ortak, dünya koordinatlı isim levhası bağlar. 18 onaylı bileşenden küçültülmüş ortak ikon atlası, takım rengine dönüştürülmüş yeşil maske ve beyaz levha kullanılır. Native decal teamColors: true ile sahiplik görseli motorun renklerine bağlı; ekonomik ikonların anlam rengi değişmez. İsimler V47 metadata; ikinci satır county için bağlı merkez, capital için CAPITAL. S02 development sayacı yalnız geçici görsel kademe (0, 1–3, 4–6, 7–10+) olarak kullanılır, gerçek 2019 şehir seviyesi değildir. Kaynak birimleri mevcut resource_badge.png işaretini korur; kaynak türü atlası sonraki aşama. Seçilmiş sahibi için gerçek yerel nüfus, food stock ve treasury gösterilir, public order/net income henüz simüle edilmediğinden sahte veri yok. 100000 ve üstü değerler native seçili birim menüsünden okunur. Portre/sancak, gerçek fraksiyon adı, haritaya spawn, 2019 kademe verisi, zoom/ekran ölçek ayarı ve multiplayer/Android doğrulaması açık. Harita ve simülasyon kodu değişmedi. Görsel kabul prototipe aittir; aday için motor testi henüz yapılmadı.
