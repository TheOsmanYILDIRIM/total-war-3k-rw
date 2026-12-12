# Total War 3K — Ana geliştirme planı
Durum: **Tasarım / veri araştırması**. Revizyon 2 — eş zamanlı stratejik turlar ve otomatik muharebe (kullanıcı onaylı). Kaynak baz: `f5169264779b67e324cf979605d6535e6efff6a0`.
Hedef: Rusted Warfare 1.15 üzerinde Total War: Three Kingdoms tarzı **tur bazlı stratejik sefer + gerçek zamanlı taktik savaş**. Modifiye APK veya özel motor zorunlu olmayacak. CNKD yalnız otomatik davranış testi için kullanılacak.

## 1. Mevcut temel ve kaynaklar
- Kaynaklar: `TW3K ALL Unit Stats.xlsx` (ön inceleme: 205 benzersiz birim kaydı, 40 sütun; Romance/Records ayrımı gerekli), `Units/`, `Generals/`, `Buildings/Town/`, `data/templates/`, `Templates/EasySquads/`, `factions/`, `all-units.template`. Excel ham değerlerini koru.
- Mevcut şehir kademeleri, nüfus, yerel yiyecek, prestij, moral, yorgunluk, zırh ve mühimmat kaynakları var; çalışır oldukları henüz kanıtlanmadı. Faction picker örneği ve Cao Cao mevcut. Bunları doğrudan yeni mekaniklerle çakıştırma; önce kullanım grafiğini çıkar.
- Kamu reposunda 91 PNG bilinçli olarak yok. Grafikler olmadan tam mod testi/oynanabilir paket iddia etme. `mod-info.txt` içindeki AoE II açıklaması eski şablondan kalmış.
- Excel ile INI farklılıkları (Archer Militia menzil 200/180, mühimmat 19/9) ve anormal saldırı hızı sayıları araştırılmalı. Değerleri kaynak, sürüm, birim ve dönüşüm kuralı ile sakla. Hatalı/eksik veriyi uydurma.
- Kaynak önceliği: kullanıcının lisanslı oyunundan orijinal DB tabloları (sürüm kaydı ile; ham oyun dosyalarını yayımlama); [RPFM](https://github.com/Frodo45127/rpfm) ve [şemaları](https://github.com/Frodo45127/rpfm-schemas); [Royal Military Academy](https://www.honga.net/totalwar/three_kingdoms/?l=en) (sürüm farkını kaydet); [Total War Wiki](https://totalwar.fandom.com/wiki/Unit_(Total_War:_Three_Kingdoms)) ve oyun içi ölçüm. Topla: roster/fraksiyon, karakter/maiyet, hasar/zırh/kalkan, saldırı süresi, mühimmat, hız/kütle, moral/yorgunluk/formation etkileri, binalar/teknoloji/ikmal/ekonomi, bölgeler ve bağlantılar. Her alan için kaynak + tablo/satır + ölçü birimi + güven durumu.
- RW sözdizimi: RW Modding Toolkit v0.4.0 yerel 1.15 referansı ve [resmî değişiklik günlüğü](https://corrodinggames.com/rusted_warfare_changelog). Harita: [TMX trigger referansı](https://rustedwarfare.fandom.com/wiki/Custom_Maps). Benzer grand strategy/RTS örneği: [Rusted Ambition](https://steamcommunity.com/sharedfiles/filedetails/?id=2958756914); yalnız tasarım örneği, tur sistemi veya kaynak kodu erişimi doğrulanmış değil.

## 2. Mimari karar: iki katman, tek kayıt
İlk sürümde **tek TMX harita içinde stratejik harita ve fiziksel olarak ayrılmış savaş alanı**. Savaş alanı yalnız çatışma sırasında aktif birimler taşır; diğer ordular stratejik simgeler/kayıtlar olarak kalır. Her stratejik ordu tek marker; tabur savaşta tek ana mantıksal birim, askerler ağırlıklı olarak görsel temsil. Kamera geçişi ve uzak alan görünürlüğü gerçek istemcide test edilmeden otomatik kamera garantisi yok. Gerekirse oyuncu mini harita/alan işaretçisiyle geçer. Ayrı TMX arasında otomatik kalıcı durum taşıma/harita yükleme için doğrulanmış native mod API'si yok; dış sefer uygulaması veya motor değişikliği ancak native prototip yetersizse ayrı karar.
- Tek otorite: kalıcı campaign controller, global turn index, phase, readyFactions, orderQueue, battleQueue, turn/phase revision; her muharebe için benzersiz battleId ve durum. Fraksiyon controller ve bölge/ordu/tabur kayıtları kararlı ID ile bağlı. Native memory, kaynak ve mesajlar kullanılacak; doğrudan referans/ID ve olay bazlı iletişim, sürekli global tarama yok.
- Bölgeler/komşuluk harita tasarımından üretilir. Ordu hareketi serbest RTS emri değil, komşu bölge seçimi ve hareket puanı harcaması; marker görsel konumu sonuçtur, otorite değildir. Sahte/tekrar emir, başka fraksiyon adına emir, hazır olarak kilitlenmiş oyuncunun yeni emri ve savaş aşamasındaki tüm stratejik emirler reddedilir.
- Sefer simülasyonu RW'nin global saatini durdurmaya çalışmaz; **stratejik işlemler yalnız tur olayında** yürür. Native zamanlı ekonomi/üretim ve savaş trigger'ları sefer kayıtlarına uygulanmayacak. Marker varyantları saldırısız, kendi hareketi olmayan ve normal üretim yapmayan birimler olmalı. Savaş katmanı normal RTS.
- Save/load aynı haritada native kayıt mekanizmasıyla hedeflenir; hafıza, referans, phase ve uygulama kayıtlarının geri yüklenmesi zorunlu test. Oyuncu maçtan çıkıp başka harita yüklediğinde aktarım varsayılmaz.

### Tur / savaş durum makinesi — onaylı eş zamanlı sistem
```
STRATEGY_PLAN (tüm fraksiyonlar eş zamanlı emir verir)
    -> COMMIT_ORDERS (herkes hazır / geçerli tur sonu politikası)
    -> RESOLVE_ORDERS (çakışmalar ve muharebe kuyruğu)
    -> BATTLE_PHASE (bütün stratejik harita kilitli)
       |-- AI vs AI: AUTO_RESOLVE (arena yok)
       |-- İnsan katılımlı: DEPLOY -> RTS_BATTLE -> RESULT
       +-- tüm sonuçlar hazır
    -> APPLY_RESULTS (tek uygulama ve tur kapanışı)
    -> STRATEGY_PLAN (turn + 1)
```
- Tüm insanlar aynı anda şehir, üretim, ikmal, hareket, diplomasi ve araştırma emirleri verir; AI aynı kurallarla planlar. Hazır olmak emirleri kilitler. Hazır oyuncu diğerlerinden önce yeni tura geçemez. Tur süresi/bağlantı kopması politikası ayrı tasarım kararıdır; duvar saati senkron simülasyon otoritesi değildir.
- Emirler tur başlangıcı durumuna göre doğrulanır; kaynak/hareket puanı rezervasyonları, karşılıklı saldırı, ortak hedef, çapraz hareket ve takviye çakışmaları deterministik çözüm sırasıyla işlenir. Aynı ordunun çelişkili savaşlara katılması engellenir; öncelik ve beraberlik kuralları önceden tanımlanır, ağ mesajının geliş sırasına bağlanmaz.
- Muharebe listesi kesinleştiğinde **bütün stratejik harita herkes için kilitlenir**. Savaşmayanlar şehir geliştiremez, asker üretemez, hareket edemez, fetih veya ekonomik avantaj kazanamaz. Stratejik sonuç beklerken taktik izleme veya izinli müttefik desteği opsiyoneldir ve prototipte zorunlu değildir.
- Her battleId için katılımcılar, bölge/zemin, roster, tabur ID/tip, mevcut asker-can, mühimmat, komutan, moral/yorgunluk ve ikmal snapshot'ı alınır. İnsan katılımlı bağımsız muharebeler kapasite uygunsa ayrı izole arenalarda eş zamanlı, kapasite doluysa kuyrukta yürür. İlk prototip tek arena; çoklu arena ancak izolasyon/görüş/performans testinden sonra.
- DEPLOY: yalnız ilgili roster'dan taktik taburlar üret, sefer kayıtları pasif kalır. Gerçek taktik emir ve saldırı yalnız ilgili BATTLE_ACTIVE durumunda geçerli. Başka arenaya geçiş ve başka muharebeye müdahale engellenir.
- RTS_BATTLE: savaşabilir birlik kalmaması, çekilme veya senaryo hedefi ile sonuç oluşturulur. Kaçan tabur otomatik ölü sayılmaz. Kampanya genel zaferini erken tetikleme. Savaş süresi ve çıkmaz çözümü ayrıca tasarlanır.
- APPLY_RESULTS: RTS ve otomatik savaş aynı BattleResult sözleşmesini kullanır. Tabur/ordu ID bazında kayıp, yaşayan, çekilen, mühimmat, komutan durumu, bölge sahipliği ve geri çekilme hedefini doğrula. battleId + appliedRevision ile yalnız bir kere uygula, sonra taktik birimleri temizle. Bütün sonuçlar kesinleşmeden hiçbir fraksiyona yeni stratejik tur açılmaz. Ekonomi, nüfus ve ikmal tur başına tam bir kez işlenir; savaşın gerçek zaman süresine göre üretim yapılmaz. Save/load sırasında emirler, hazır durumları, kuyruk ve uygulama kayıtları korunmalı; yarım işlem tekrar uygulanmamalı.
- Tek oyuncu da aynı akışı kullanır: insan ve AI planı, emir çözümü, savaşlar, ortak sonuç, yeni tur. Böylece ayrı ve çelişkili iki kampanya motoru oluşmaz.

### Otomatik muharebe (auto-resolve) — kullanıcı onaylı
- **Yalnız AI katılımcılı bütün savaşlar zorunlu otomatik çözülür.** Gerçek taktik birim, arena, animasyon, projectile, yol bulma veya saniyeler süren savaş simülasyonu oluşturulmaz. Oyuncu AI ordularının kendi aralarındaki savaşlarını beklemez.
- İnsan katılımlı muharebelerde RTS varsayılanı; isteğe bağlı hızlı sonuç önerisi. İnsanlar arası savaşta tek tarafın otomatik sonucu zorlamaması, tüm insan katılımcıların onayı önerilir. İnsan tarafından yönetilen müttefik/takviye varsa AI-only sayılmaz. Bu seçim ve onay arayüzü prototipte doğrulanacak.
- Otomatik çözüm bir ayrı basit sayısal savaş modeli olacak, gerçek RW savaşının birebir simülasyonu olduğu iddia edilmeyecek. Roster başına mevcut asker/can, yakın/uzak saldırı ve zırh delme, zırh/kalkan, mühimmat, sınıf karşıtlığı (süvari/mızrak vb.), moral, yorgunluk, komutan, ikmal, savunma ve arazi etkilerini doğrulanmış katalogdan al. İlk sürümde yalnız anlamlı ve mevcut alanları kullan; eksik katsayı uydurma. Sadece toplam güç veya asker sayısıyla sonuç verme.
- Önerilen düşük maliyetli çözüm: taburları rol bazlı grupla; sınırlı sayıda soyut çatışma adımında menzilli/muharebe etkisi, karşıtlık, kayıp, mühimmat ve moral hesapla; bozulan birlik çekilir, kalan güç güncellenir. Üst sınır sabit; birim başına sürekli trigger ve bütün askerleri karşılıklı tarama yok. Sonuç tabur bazında paylaştırılır; olmayan asker oluşturulmaz, mevcut gücün üzerinde kayıp yazılmaz. Kazanan, çekilme, bölge değişimi ve iki tarafın kayıpları aynı BattleResult sözleşmesine döner. Kesin formül, adım sayısı ve katsayılar veri ve karşılaştırmalı testlerle belirlenecek.
- Aynı başlangıç snapshot'ı, aynı sürüm ve aynı deterministik seed aynı sonucu üretmeli; bağımsız istemci rastgeleliği ve duvar saati yok. Muharebe öncesi insan için tahmini risk/kayıp aralığı gösterimi önerilir; sonuç ancak onaylı emirle kesinleşir.
- Kalibrasyon: aynı roster/zemin/başlangıç koşuluyla gerçek RTS deneylerini CNKD ve gerektiğinde orijinal RW'de çalıştır, otomatik sonuçla karşılaştır. Dengeli güç, ezici üstünlük, mızrak-süvari, menzilli/mühimmatsız, savunma avantajı, zayıf moral ve yorgunluk, çekilme, kuşatma ve asimetrik kayıplar için ayrı senaryo. Otomatik çözümün kabul toleransları deneyden önce tanımlanır; her iki modelin çıktıları ayrı kanıt olarak saklanır.
- Çok oyunculu kabul kapısı: AI-only savaş gerçek arena açmamalı, aynı ordunun iki savaşta kullanılması engellenmeli, strateji aşaması bütün insanlar hazır olmadan kapanmamalı, savaş aşamasında tüm stratejik ilerleme sıfır olmalı, bütün sonuçlar tek kez uygulanmalı. 10/50/100 AI savaşı için tur sonu işlem maliyeti ve gecikme ölçülür; hedef hızlı sonuçtur, henüz süre garantisi yok.
- Native INI/memory/mesaj yüzeyinde bu sayısal çözümün ve eş zamanlı emir/sonuç koordinasyonunun uygulanabilirliği test edilecek. Özel motor veya dış sunucu gerektiren yöntem sessizce zorunlu hale getirilmeyecek.

### Veri şeması (mantıksal, henüz native temsile dönüşmedi)
Faction: id, treasury, food, prestige, research, relations, turn, ready, reservedResources, orderRevision.
Region: id, owner, neighbors, settlementTier, population, food, buildings, recruitmentQueue.
Army: id, faction, region, general, movePoints, supply, roster.
Regiment: id, typeId, armyId, soldiers/maxSoldiers, hp, ammo, experience, morale/fatigue policy.
Battle: id, participants, region, preBattleRoster, mode (auto/RTS), phase, seed, result, appliedRevision.
BattleResult: battleId, winner/draw, regimentDeltas, retreatDestinations, commanderOutcomes, regionOutcome, resultRevision, resolverVersion.
Order: id, factionId, turn, actorId, action, target, reservedCost, revision.
Unit catalog: sourceId, version, faction eligibility, mode, class, stat values/units, source provenance, normalized RW config. Birim verisi ile kampanya durumu ayrı.
Native 1.15 referansında doğrulanan yapı taşları: `setUnitMemory`, `sendMessageTo` + `autoTriggerOnEvent`, `setCustomTarget1/2`, `spawnUnits`, `teleportTo`, `deleteSelf`, `convertTo`, `isActive/isVisible/isLocked`, `addGlobalTeamTags/removeGlobalTeamTags`, `addResourcesWithLogic`, `addWaypoint_type`. Bunların birlikte çalışması, save/load kalıcılığı, tur yetkilendirme ve tüm emir engelleme henüz engine testinden geçmedi.

## 3. Aşamalar ve çıkış ölçütleri
- [ ] 01 Veri araştırması: ham Excel korunmuş; sayısal/anlamsal hatalar ve provenance; 5 başlangıç tipi + Cao Cao için kaynağa bağlı katalog; bölge/yerleşim/ordu verileri.
- [ ] 02 **Çift katman feasibility prototipi (erken kapı)**: 3–5 komşu bölge, 2 fraksiyon, 2 ordu, 1 arena, 1 tur bütçesi. Eş zamanlı emir/hazır bariyeri (iki fraksiyon), tüm stratejinin kilitlenmesi, ekonomi bir kez, temasla RTS savaş, AI-only arena açmadan otomatik savaş, ortak kayıp dönüşü, tüm savaşlar bitince yeni tur, ikinci savaş, save/load. Placeholder sanat; gerçek motor+istemci kanıtı. Bu geçmeden tam dünya/roster üretme.
- [ ] 03 Merkezi birim veri sistemi: sürümlü şema, ham/normalleştirilmiş değer ayrımı, deterministik INI üretimi; Sabre Militia, Ji Militia, Archer Militia, Mounted Sabre Militia ve Cao Cao pilotu.
- [ ] 04 Hasar, zırh, zırh delme, kalkan/kaçınma; mevcut yüksek geçici zırh yaklaşımını ölç ve karşılaştır.
- [ ] 05 Tabur geometrisi, asker kayıpları ve formasyon; görsel/mantıksal tabur maliyeti ölçümü.
- [ ] 06 Hareket, hücum, süvari ve mızrak karşıtlığı; hareketsiz hedef, farklı açı ve menzil senaryoları.
- [ ] 07 Moral, kaçış, toparlanma; flank algılama ve komutan kaybı; koşullu olaylar, sınırlı sorgu.
- [ ] 08 Yorgunluk ve mühimmat: eşik çakışmalarını ve çifte tüketimi araştır; gerçek motor kontrolü.
- [ ] 09 Komutanlar, maiyetler, yetenekler ve fraksiyon roster/recruitment; Romance/Records ayrı karar.
- [ ] 10 Şehirler, nüfus, ekonomi, ikmal; mevcut gerçek zamanlı generation_resources yerine kampanya moduna özgü tur işlemleri; RTS skirmish modu korunur.
- [ ] 11 Teknoloji, diplomasi, bölgesel gelişim; AI planlama ve zorunlu AI-vs-AI auto-resolve, insan için isteğe bağlı hızlı sonuç; ortak BattleResult, gerçek RTS ile kalibrasyon, çoklu arena/barrier testleri.
- [ ] 12 Yapay zekâ, dengeleme, mobil performans, save/load ve multiplayer doğrulaması; tam kampanya/harita kapsamı ölçümlerden sonra.

## 4. Kanıt ve performans kapıları
- Mevcut test altyapısı: [CNKD NEXT 2.3.2 senaryosu](https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/actions/runs/49024312807), ayrı `test/rw-headless-engine` dalı; 12/12 olumlu + kasıtlı hatada beklenen iki olumsuz. Bu sonuç mevcut 3K modunu veya seferi doğrulamaz.
- Faz başına önce küçük gerçek motor testi: geçerli ve geçersiz emir; komşuluk/hareket bütçesi; hazır bariyeri ve çakışma çözümü; savaşta herkesin stratejik kilidi; ekonomi bir kere; RTS/auto roster ve ortak sonuç; AI-only sıfır taktik birim; kayıp/ölüm; deterministik tekrar; tekrar sonuç mesajı; bütün savaşlardan sonra yeni tur; kayıt ve yeniden yükleme. Beklentileri testten önce bağımsız belirle. Gerçek motor ölçümü ile statik sonucu ayır. Orijinal RW 1.15 istemci, Android, görsel UI, kayıt ve ağ ayrı kanıtlar.
- Mobil: sürekli her asker/ordu çevre taraması yok. Kampanya tur başında/sonunda işlem, pasif kayıtlar; yalnız aktif savaş taburları gerçek zamanlı simüle edilir. 20/50/100 tabur yüklerini ölç; sabit FPS iddiası ölçülmeden yok. Harita boyutu, grafik, arena sayısı profil sonrası.
- Alternatif karar noktası: native tek harita gerçek istemcide kabul edilebilir geçiş/izolasyon veya save/load sağlayamazsa, harici campaign companion + RW savaş senaryosu ve sonuç köprüsü fizibilitesi ayrı değerlendirilir. Otomatik harita geçişi ve dış dosya erişimi varsayılmaz.

## 5. Sonraki iş
01 veri kataloğu ve 02 küçük kampanya-savaş prototipi için gereken native yetenekler doğrulanacak. Bu belge kanonik geliştirme planıdır; her aşamada gerçek çıktı/kanıt bağlantısı ve durum güncellenir. Eş zamanlı stratejik planlama, savaşta global strateji kilidi ve AI-only otomatik sonuç zorunlu tasarım kararlarıdır. Henüz hiçbir yeni oyun mekaniği uygulanmadı.
