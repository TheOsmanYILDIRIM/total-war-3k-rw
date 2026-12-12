# Total War 3K — Ana geliştirme planı
Durum: **Tasarım / veri araştırması**. Revizyon 1. Kaynak baz: `f5169264779b67e324cf979605d6535e6efff6a0`.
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
- Tek otorite: kalıcı campaign controller, global turn index, phase, activeFaction, battleId, turn/phase revision. Fraksiyon controller ve bölge/ordu/tabur kayıtları kararlı ID ile bağlı. Native memory, kaynak ve mesajlar kullanılacak; doğrudan referans/ID ve olay bazlı iletişim, sürekli global tarama yok.
- Bölgeler/komşuluk harita tasarımından üretilir. Ordu hareketi serbest RTS emri değil, komşu bölge seçimi ve hareket puanı harcaması; marker görsel konumu sonuçtur, otorite değildir. Sahte/tekrar emri, düşman turu ve savaş sırasında geçersiz sefer eylemi reddedilir.
- Sefer simülasyonu RW'nin global saatini durdurmaya çalışmaz; **stratejik işlemler yalnız tur olayında** yürür. Native zamanlı ekonomi/üretim ve savaş trigger'ları sefer kayıtlarına uygulanmayacak. Marker varyantları saldırısız, kendi hareketi olmayan ve normal üretim yapmayan birimler olmalı. Savaş katmanı normal RTS.
- Save/load aynı haritada native kayıt mekanizmasıyla hedeflenir; hafıza, referans, phase ve uygulama kayıtlarının geri yüklenmesi zorunlu test. Oyuncu maçtan çıkıp başka harita yüklediğinde aktarım varsayılmaz.

### Tur / savaş durum makinesi
```
TURN_ACTIVE -> END_TURN -> NEXT_FACTION -> TURN_ACTIVE
    |
    +-> BATTLE_PREP -> DEPLOY -> BATTLE_ACTIVE
                            -> BATTLE_RESOLVE -> TURN_ACTIVE
```
- Oyuncu turunda şehir, üretim, ikmal, hareket, diplomasi/araştırma; AI turunda bütçeli kararlar; ekonomi, büyüme ve ikmal bir kez ilgili tur kapanışında. Savaş olursa aktif fraksiyon, hareket bütçesi ve sıra saklanır; tur ilerlemez.
- BATTLE_PREP: saldırgan/savunan roster, bölge/zemin, tabur ID/tip/başlangıç mevcut asker-can/mühimmat/moral gibi aktarılacak alanlar, komutan ve hareket maliyeti snapshot; tek battleId, sefer emirleri kilitli. İlk prototipte tek savaş arenası ve aynı anda tek muharebe.
- DEPLOY: roster'dan gerçek taburlar üret, kampanya kayıtları saldırılmaz/pasif, deployment ayrı faz. Savaş başlangıcını oyuncu onayı veya AI kararı tetikler. Gerçek taktik emirler ve native saldırı yalnız BATTLE_ACTIVE boyunca geçerli olmalı (bunun kilitlemesi prototip kapısı).
- BATTLE_RESOLVE: tarafın savaşabilir taburu kalmadı / çekilme / senaryoya özel hedef; kampanya genel galibiyetini erken tetikleme. Tabur/ordu kimliğine göre yaşayanlar, ölüler, kayıplar, mühimmat, komutan ve bölge değişimini tek sonuç paketine topla. Kayıpları tabur HP'den dönüşümle hesaplamak ayrı tasarım; gerçek asker modeli yoksa tek tek asker öldü diye iddia etme.
- Tek uygulama: battleId + applied işareti + state revision. Önce sonuç hazırlanır, sonra kampanya kayıtları bir kez güncellenir, ardından taktik birimler temizlenir. Yarım işlemde tekrar uygulama yok; kayıttan dönüş test edilmeden garanti yok. Kaçan tabur silinmiş sayılmaz; toparlanma/çekilme politikası veriyle tasarlanır. Savaş bittikten sonra önceki fraksiyonun turuna dön.
- AI aynı geçerli emirleri kullanmalı. Sıra dışı hareket, komut yağmuru, faz atlama ve eşzamanlı battleId yaratma reddedilir. Multiplayer/çok oyunculu sıra kontrolü ilk prototip kapsamı değil; deterministik eşzamanlılık sonra.

### Veri şeması (mantıksal, henüz native temsile dönüşmedi)
Faction: id, treasury, food, prestige, research, relations, turn.
Region: id, owner, neighbors, settlementTier, population, food, buildings, recruitmentQueue.
Army: id, faction, region, general, movePoints, supply, roster.
Regiment: id, typeId, armyId, soldiers/maxSoldiers, hp, ammo, experience, morale/fatigue policy.
Battle: id, participants, region, preBattleRoster, phase, result, appliedRevision.
Unit catalog: sourceId, version, faction eligibility, mode, class, stat values/units, source provenance, normalized RW config. Birim verisi ile kampanya durumu ayrı.
Native 1.15 referansında doğrulanan yapı taşları: `setUnitMemory`, `sendMessageTo` + `autoTriggerOnEvent`, `setCustomTarget1/2`, `spawnUnits`, `teleportTo`, `deleteSelf`, `convertTo`, `isActive/isVisible/isLocked`, `addGlobalTeamTags/removeGlobalTeamTags`, `addResourcesWithLogic`, `addWaypoint_type`. Bunların birlikte çalışması, save/load kalıcılığı, tur yetkilendirme ve tüm emir engelleme henüz engine testinden geçmedi.

## 3. Aşamalar ve çıkış ölçütleri
- [ ] 01 Veri araştırması: ham Excel korunmuş; sayısal/anlamsal hatalar ve provenance; 5 başlangıç tipi + Cao Cao için kaynağa bağlı katalog; bölge/yerleşim/ordu verileri.
- [ ] 02 **Çift katman feasibility prototipi (erken kapı)**: 3–5 komşu bölge, 2 fraksiyon, 2 ordu, 1 arena, 1 tur bütçesi. Tur dışı emir reddi, ekonomi bir kez, temasla savaş, gerçek saldırı, kayıp dönüşü, aynı tur, ikinci savaş, save/load. Placeholder sanat; gerçek motor+istemci kanıtı. Bu geçmeden tam dünya/roster üretme.
- [ ] 03 Merkezi birim veri sistemi: sürümlü şema, ham/normalleştirilmiş değer ayrımı, deterministik INI üretimi; Sabre Militia, Ji Militia, Archer Militia, Mounted Sabre Militia ve Cao Cao pilotu.
- [ ] 04 Hasar, zırh, zırh delme, kalkan/kaçınma; mevcut yüksek geçici zırh yaklaşımını ölç ve karşılaştır.
- [ ] 05 Tabur geometrisi, asker kayıpları ve formasyon; görsel/mantıksal tabur maliyeti ölçümü.
- [ ] 06 Hareket, hücum, süvari ve mızrak karşıtlığı; hareketsiz hedef, farklı açı ve menzil senaryoları.
- [ ] 07 Moral, kaçış, toparlanma; flank algılama ve komutan kaybı; koşullu olaylar, sınırlı sorgu.
- [ ] 08 Yorgunluk ve mühimmat: eşik çakışmalarını ve çifte tüketimi araştır; gerçek motor kontrolü.
- [ ] 09 Komutanlar, maiyetler, yetenekler ve fraksiyon roster/recruitment; Romance/Records ayrı karar.
- [ ] 10 Şehirler, nüfus, ekonomi, ikmal; mevcut gerçek zamanlı generation_resources yerine kampanya moduna özgü tur işlemleri; RTS skirmish modu korunur.
- [ ] 11 Teknoloji, diplomasi, bölgesel gelişim; önce basit AI ve AI otomatik sonuç seçeneği (oyuncu savaşlarının RTS olması öncelik).
- [ ] 12 Yapay zekâ, dengeleme, mobil performans, save/load ve multiplayer doğrulaması; tam kampanya/harita kapsamı ölçümlerden sonra.

## 4. Kanıt ve performans kapıları
- Mevcut test altyapısı: [CNKD NEXT 2.3.2 senaryosu](https://github.com/TheOsmanYILDIRIM/total-war-3k-rw/actions/runs/49024312807), ayrı `test/rw-headless-engine` dalı; 12/12 olumlu + kasıtlı hatada beklenen iki olumsuz. Bu sonuç mevcut 3K modunu veya seferi doğrulamaz.
- Faz başına önce küçük gerçek motor testi: geçerli ve geçersiz emir; komşuluk/hareket bütçesi; ekonomi bir kere; savaş roster'ı; kayıp/ölüm; tekrar sonuç mesajı; savaş sonrası geri dönüş; kayıt ve yeniden yükleme. Beklentileri testten önce bağımsız belirle. Gerçek motor ölçümü ile statik sonucu ayır. Orijinal RW 1.15 istemci, Android, görsel UI, kayıt ve ağ ayrı kanıtlar.
- Mobil: sürekli her asker/ordu çevre taraması yok. Kampanya tur başında/sonunda işlem, pasif kayıtlar; yalnız aktif savaş taburları gerçek zamanlı simüle edilir. 20/50/100 tabur yüklerini ölç; sabit FPS iddiası ölçülmeden yok. Harita boyutu, grafik, arena sayısı profil sonrası.
- Alternatif karar noktası: native tek harita gerçek istemcide kabul edilebilir geçiş/izolasyon veya save/load sağlayamazsa, harici campaign companion + RW savaş senaryosu ve sonuç köprüsü fizibilitesi ayrı değerlendirilir. Otomatik harita geçişi ve dış dosya erişimi varsayılmaz.

## 5. Sonraki iş
01 veri kataloğu ve 02 küçük kampanya-savaş prototipi için gereken native yetenekler doğrulanacak. Bu belge kanonik geliştirme planıdır; her aşamada gerçek çıktı/kanıt bağlantısı ve durum güncellenir. Henüz hiçbir yeni oyun mekaniği uygulanmadı.
