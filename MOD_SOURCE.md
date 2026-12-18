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
