# Social Empires TR: mühendislik standardı ve iş listesi

1 Ocak 2027. İncelenen sürüm: `15b1080` (`claude/nifty-turing-e7zrrw`).

İşaretler: ✔ kodda ya da çalıştırarak görüldü, ◐ koddan çıkarım, ? denenmedi.
Sayısal hedefler aksi yazılmadıkça **öneridir**, standardın kendi sayısı değildir.

## 1. Mimari karar

**Yeniden yazma (big-bang rewrite) yapılmaz.** Eski Flash istemcisi kuralların sahibi olarak kalır. Değişiklik dört yöntemle
yapılır:

| Endüstri terimi | Anlamı | Bu projedeki karşılığı |
|---|---|---|
| **Strangler Fig** [1][2] | Eskiyi bir anda değil, parça parça değiştirmek | `android/` → `mobil/` geçişi |
| **Anti-Corruption Layer** [1] | Eski sistemin tuhaflığını yeni koda sızdırmayan ara katman | `istemci.py`, `swf_yama.py` |
| **Seam** [3] | Kodu yerinde düzenlemeden davranışı değiştirebildiğin nokta | `swf_yama.py` içindeki yama tabloları |
| **Command Pattern** [4] | Her oyuncu işlemini kayıtlı bir komut olarak ele almak | `@komut` kaydı ve `komut_gunlugu.jsonl` |

## 2. Ölçülebilir kalite hedefleri

Çerçeve: ISO/IEC 25010:2023 ürün kalite modeli [5]. Dokuz özelliğin hepsi değil, bu projede risk taşıyanlar alındı.

| Nitelik | Senaryo | Kabul ölçütü |
|---|---|---|
| Güvenilirlik | Kayıt yazılırken süreç öldürülür | 1.000 denemede bozuk ya da kayıp köy: 0 |
| Güvenilirlik | APK eskisinin üstüne kurulur | Köyün özeti (SHA-256) kurulumdan önce ve sonra aynı |
| Performans | Gerçek tablette 10 dakika oyun | 50 ms'yi aşan karelerin oranı %25'in altında. Bu, Android'in "slow session" sınırıdır [6]; asıl hedef %5 |
| Bakım kolaylığı | Yeni modül bağımlılığı eklenir | Döngüsel bağımlılık sayısı artmaz, CI denetler |
| Uyumluluk | SWF yaması eklenir | Beklenen bayt kodu bulunamazsa dosya değişmez ve test düşer |

`docs/KALITE.md` oyuncunun gözünden ölçüttür ve geçerli kalır. Bu tablo onun teknik karşılığıdır.

## 3. Bulgular

### B1. Yeni uygulamada kalıcı imza yok ✔ — Yüksek

`mobil/app/build.gradle.kts` kalıcı anahtarı (`SE_IMZA_DOSYASI`) destekliyor. Eski uygulamanın `android.yml` akışı bu anahtarı
hazırlıyor, **`mobil.yml` ise hiç vermiyor**. APK bu yüzden geçici anahtarla imzalanıyor.

Android, sertifika aynı değilse (ya da geçerli bir anahtar geçiş kanıtı yoksa) güncellemeyi kabul etmez. Kaldırmak ise uygulama
verisini siler [7].

**Yapılacak:** `android.yml`'deki imza adımı ve güvenlik sınırları `mobil.yml`'ye taşınır. Anahtar depoya girmez. Sahibine anahtarı
üretme, GitHub'a ekleme ve **iki ayrı yerde yedekleme** adımları tek tek yazılır.

**Kabul:** İki ayrı CI derlemesinin sertifika özeti aynı. İkincisi birincinin üstüne kurulunca köy yerinde.

### B2. Kayıt yazımında son adım eksik ✔ — Orta

`kayit.py` `save_session`: geçici dosya → `fsync` → `os.replace`. Sıra doğru, ama **klasöre `fsync` yapılmıyor**. Taşınabilir
dayanıklılık için rename'in yapıldığı klasörün de `fsync` edilmesi gerekir [8]. Etkisi dar: elektrik kesintisi ya da ani kapanmada
son kayıt kaybolabilir.

`.bak` dosyası da `copyfile` ile doğrudan üstüne yazılıyor; o an kesilirse yedek yarım kalır. Asıl kayıt etkilenmez.

**Yapılacak:** Ortak `atomik_yaz()` işlevi: geçici dosya, dosya `fsync`, `os.replace`, klasör `fsync`. Windows'ta klasör `fsync`
atlanır. `.bak` da aynı yoldan yazılır. Klasör `fsync` maliyeti tablette ölçülür.

**Kabul:** Her adımın arasında süreci öldüren hata aşılama (fault injection) testi.

### B3. Modüller birbirine düğümlü ✔ — Orta

`oyun/` içe aktarma grafiği ölçüldü:

- İşlev içindekiler dahil **48 modülün 22'si tek bir döngüsel bağımlılık kümesinde**.
- Yalnızca dosya başındaki içe aktarmalarla küme 14 modül. Merkezi `sunucu.py`: uçlar `app`'i ondan alıyor.

**Yapılacak:** `komutlar.py`'yi bölmek öncelik değil: en uzun işlevi 43 satır, dosya büyük ama parçaları küçük. Öncelik yön:

```
sunum   : sunucu, istemci, uygulama, diyar, profil, tasima ...
   ↓
kural   : komutlar, dunya, pvp, turnuva, ekonomi ...
   ↓
altyapı : kayit, config, yollar, zaman
```

Uçlar `app` yerine Flask `Blueprint` kullanır. Her PR tek bir döngüyü çözer, davranış değiştirmez.

**Kabul:** **Architectural Fitness Function** [9]: `import-linter` CI'da çalışır, bugünkü ihlaller istisna listesine yazılır, liste
yalnızca kısalır.

### B4. Harita ile menüyü ayırmanın yolu var ◐ — görsel işin ön koşulu

Sabitlenen Ruffle sürümünün (`f6e1b2d7`) kaynağı okundu:

| Yol | Ruffle desteği | Değerlendirme |
|---|---|---|
| Haritaya `ColorTransform` | Çekirdek özellik | **İlk denenecek.** Renk havası için en ucuz aday |
| Harita ile menü arasına `MULTIPLY` ışık katmanı | Var | **Asıl aday.** Gece ve meşale ışığı |
| Haritaya `ColorMatrixFilter` | Var | Riskli: filtre, nesnenin tamamını ayrı dokuya çizdirir; büyük haritada pahalı |
| Bitmiş kareye shader | Motoru çatallamak gerekir | En son çare: menüler de boyanır |

Işık katmanını ayrı çizip sahneyle çarpmak 2D oyunlarda yerleşik bir yöntemdir [10][11].

Hedef sıra: `zemin → binalar ve birimler → ışık katmanı → menüler`

**Spike (en çok 1 oturum):** İstemcide harita ile menünün ayrı kaplarda olduğu bayt kodundan doğrulanır. Sonra yalnızca düz renkli
tek bir `MULTIPLY` katmanı konur, tablette kare süresi ölçülür.

**Devam ölçütü:** Menü piksellerinin farkı 0 ve kare süresi artışı 4 ms'nin altında. Tutmazsa iş durur, sahibine seçenekler yazılır.

### B5. Oturum belgeleri şişmiş ve eskimiş ✔ — Orta

`BULGULAR.json` 347 KB. `DEVIR.md` hâlâ PR #39'u açık gösteriyor. Claude Code belgesi, bağlam doldukça başarımın düştüğünü yazar [12].

**Yapılacak:** Kapanmış maddeler silinmeden `BULGULAR-ARSIV.json`'a taşınır. Oturumda açık işler ve tek güncel devir notu okunur.

**Kabul:** Oturum başında okunan belgelerin toplamı 40 KB'ın altında. `test_gorev.py` iki dosyayı da denetler.

## 4. Çalışma kuralları

- **Characterization test önce** [13]: Eski davranışa dokunmadan önce bugünkü sonucu kaydeden test yazılır. Bu test davranışın doğru
  olduğunu değil, değişmediğini gösterir.
- **Golden master:** `komut_gunlugu.jsonl`'dan seçilen gerçek komut dizileri sabit saat ve tohumla yeniden oynatılır, köyün son hâli
  kayıtlı sonuçla karşılaştırılır.
- **ADR** [14]: `KAR-xx` kayıtları bu işi görüyor, yeni sistem kurulmaz. Yeni kararlara bağlam, seçenekler ve sonuçlar eklenir.
- **C4 + arc42** [15]: Tek sayfa `docs/MIMARI.md`, iki çizim: sistem bağlamı ve çalışan parçalar. Fazlası yazılmaz.
- **Definition of Done:** Kabul ölçütü ölçüldü, test bozulan kodda düştü, denenmeyen şey yazıldı.

## 5. Bilerek alınmayanlar

| Yöntem | Neden |
|---|---|
| Mikroservis, Kubernetes, mesaj kuyruğu | Tek kişilik, çevrimdışı oyun |
| Oyunu Unity ya da Godot'ta yeniden yazmak | Kurallar bayt kodunda; aynı davranışı yeniden kurmak yüksek risk |
| Hemen SQLite'a geçmek | İşlem güvencesi verir [16], ama JSON kayıt çalışıyor. B2'den sonra yine kayıp görülürse değerlendirilir |
| Tam event sourcing | Komut günlüğü test ve hata bulma için yeterli |

## 6. Sıra

1. **B1** imza
2. **B2** kayıt dayanıklılığı
3. **B5** oturum belgeleri
4. **B4** harita/menü denemesi
5. Görsel efektler (yalnızca B4 geçerse)
6. **B3** bağımlılıklar, döngü döngü

Her madde ayrı PR. Birleştirme sahibinin onayıyla.

## 7. Kaynaklar

Kitapların tamamı okunmadı; yazarların açık sayfaları, tanıtım bölümleri ve kitabı anlatan kaynaklar kullanıldı.

1. Microsoft, Strangler Fig: https://learn.microsoft.com/en-us/azure/architecture/patterns/strangler-fig
2. Martin Fowler, Strangler Fig: https://www.martinfowler.com/bliki/StranglerFigApplication.html
3. Martin Fowler, Legacy Seam (Michael Feathers, *Working Effectively with Legacy Code*): https://martinfowler.com/bliki/LegacySeam.html
4. Robert Nystrom, *Game Programming Patterns*, Command: https://gameprogrammingpatterns.com/command.html
5. ISO/IEC 25010:2023: https://www.iso.org/standard/78176.html
6. Android, Slow Sessions: https://developer.android.com/games/optimize/vitals/slow-session
7. Android, How app updates work: https://developer.android.com/google/play/app-updates
8. Crash Consistency, Communications of the ACM: https://cacm.acm.org/?p=73216
9. Ford, Parsons, Kua, Sadalage, *Building Evolutionary Architectures*; InfoQ: https://www.infoq.com/articles/fitness-functions-architecture/
10. LÖVE forumu, 2D lighting engines: https://love2d.org/forums/viewtopic.php?p=258445
11. Construct forumu, izometrik oyunda gece katmanı: https://construct.net/en/forum/construct-3/how-do-i-8/light-source-night-overlay-160456
12. Claude Code, Best practices: https://code.claude.com/docs/en/best-practices
13. Characterization test: https://en.wikipedia.org/wiki/Characterization_test
14. ADR, dpunkt (Almanca): https://www.assets.dpunkt.de/leseproben/14029/Abschnitte%204.6%20und%204.7.pdf
15. arc42 kaynakları (Almanca, İngilizce): https://arc42.org/resources/
16. SQLite as an application file format: https://sqlite.org/appfileformat.html
17. Ruffle kaynak kodu: https://github.com/ruffle-rs/ruffle/tree/f6e1b2d7f1350948931688b242840338887be56a

## 8. Bulguların kodda doğrulanması (1 Ocak 2027)

Belge eklenmeden önce her bulgu koda karşı sınandı. Yukarıdaki metin değiştirilmedi; farklar burada.

| Bulgu | Sonuç | Kanıt ve fark |
|---|---|---|
| B1 | ✔ doğru | `mobil.yml`'de `secrets` hiç geçmiyordu; `build.gradle.kts` anahtar yoksa `debug` imzasına düşüyor. Ek: eski akışta sırlar Gradle'a veriliyor; yenisinde ayrı bir iş, depo kodu çalıştırmadan imzalıyor |
| B2 | ✔ doğru, eksik | `save_session`'da klasör `fsync` yok, `.bak` `copyfile` ile doğrudan yazılıyor. Ek: `kayit_yedek.py` aynı işi kendi koduyla yapıyor; `elo.py`, `turnuva.py`, `yokken.py` ve `ayarlar.py` hiç `fsync` yapmıyor; `.bak`'tan geri koyma da (`kayit.py` `_baki_geri_koy`) doğrudan yazıyor |
| B3 | ✔ doğru, eksik | Sayılar birebir: 48 modül, 22'lik küme, yalnızca dosya başında 14; `komutlar.py`'de en uzun işlev 43 satır. Ek: ikinci bir döngü daha var, `config` ↔ `bayram_hedefleri` |
| B4 | ◐ kısmen yanlış | Harita ile menü ayrı kaplarda: ✔ (`Base/init@299` `buildingLayer`, `@489` `projectiles`; menüler sonra eklenir). Yanlış olan satır: "Bitmiş kareye shader: motoru çatallamak gerekir, menüler de boyanır". Denendi: harita kabına `blendMode = "layer"` konunca çizim listesinde ayrı bir dal olur; Ruffle'ın herkese açık `RenderTarget` arayüzüyle menüler ayrı saydam dokuya çizilip en son konur. Çatal gerekmedi, sınanan menü bölgelerinde piksel farkı 0. Tablette süre ölçülmedi |
| B5 | ✔ doğru | `BULGULAR.json` 347 KB; `DEVIR.md` satır 13 #39'u açık gösteriyor. Ek: `SORUN_COZUM.md` de 39 KB, tek başına 40 KB sınırını dolduruyor |
