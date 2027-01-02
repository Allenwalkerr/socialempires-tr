# Tam denetim: Godot sürümü ile özgün oyun

Tarih: 2 Ocak 2027. Bakılan sürüm: `claude/nifty-turing-e7zrrw`, `9734beb`.
Bu belge `PENCERE_SAHNELERI.md` ve `CANLANDIRMALAR.md` dosyalarının yerine geçer. Çelişki olursa bu geçerlidir.

## Nasıl bakıldı

- Özgün `SocialEmpires1.4.07sec.swf` açıldı: 1.924 kod dosyası tarandı, 131 arayüz ekranı ve parçası resme çevrildi.
- Godot 4.8 ile oyun 1600x1000 boyunda çalıştırıldı. Özel yapıların olduğu dolu bir deneme köyünde 35 pencerenin ve dükkânın 6 bölümünün hepsi açıldı.
- Takvime bağlı pencereler (Pazartesi ödülü, Ada Ocağı, Özel teklif) yalnız deneme kopyasında açık gösterildi.
- Dart, paket açılışı, Pazartesi kutusu ve Ruh Kazanı'na dokunulup kare kare çekildi. Kuşatma 40 saniye izlendi.

## Sonuç

| | Sayı |
|---|---|
| Yeni düzende pencere | 13 / 35 |
| Eski beyaz kartta pencere | 22 / 35 |
| Raflı dükkân bölümü | 1 / 6 (Ordu) |
| İstemcinin komutlarından Godot'un kullandığı | 83 / 158 |
| Ses | 0 (7 müzik ve 35 efekt hazır) |

Kullanılmayan 75 komutun hepsi eksik sayılmaz: bir kısmı yönetici, Facebook ve hata komutudur. Aşağıda ayrıldı.

## A. Önce düzeltilecek hatalar

Hepsi çalışan oyunda görüldü.

1. **Ruh Kazanı karışırken mor leke.** `SILUET` düz mor gölge, süzgeçsiz siyah dumanın üstüne biniyor; `/godot/ruh/duman.png` çevresine de lila hale eklenmiş. Özgünde iki süzgeç var, ikisi de `#00336A`: dışa 38 px (güç 1,59), içe 204 px (güç 0,47). Çıkacak birlik siyaha boyalı (`tint: 0`), dumanın önünde.
2. **Duman yalnız karışırken var.** `PopupSoulMixer.as`: bir birlik seçiliyken saydamlık 0,7 boy 0,75; iki birlikte 0,7 ve 1; geçişler 0,3 sn.
3. **Savaş duyuruları pencerenin üstüne yazılıyor** ("Birinci bölük! Hücum!"). `savas.gd:468` çağrısı `arayuz.bildir` ile pencerenin ortasına düşüyor. Savaş sözleri pencere açıkken gösterilmesin, kapanınca özet çıksın. Pencerenin kendi uyarıları kalsın.
4. **Özel teklif düğmeleri okunmuyor.** `dene denetim` ölçümü: "Hepsini doldur 100" yazısı 27'den 8'e küçülüyor, yine de 18 birimlik kutuya 68 birim geliyor.
5. **Özel teklif açılırken JPG yükleme hatası** (`tuval.gd:38`). Hangi resim olduğu bulunmalı.
6. **Yanardağ süsünün resmi bozuk** (dükkân, Süsler): yalnız turuncu lav şeridi görünüyor. Çok katmanlı bütün yapılar aynı yönden taranmalı. Ejderha Heykeli'nin de tepesi kesik.
7. **Köyde sağ menü okunmuyor:** et balonları ve surlar "Ödül", "Görevler", "Depo" yazılarının arkasına giriyor.
8. **Yuvarlak Masa'nın "Aç" simgesinde İngilizce "GET ALLIES"** yazıyor (`RecuadroInfo/allies.png`). Aynı klasördeki öteki düğmelerde de İngilizce yazı var.
9. **GOD-03 açık:** süzgeç uygulanmıyor, kaplama ve sert ışık çizilmiyor. Paket halkası, duman ve büyüler buna bağlı.

## B. 13 maddelik puan tablosu

1. **Sahne**
2. **Kimlik**
3. **Büyük resim**
4. **Resim önde**
5. **Liste+ayrıntı**
6. **Boş yuva**
7. **İçinde seçim**
8. **Tek ana düğme**
9. **Gri/kilit**
10. **Fiyat düğmede**
11. **Hareket**
12. **Beyaz kare yok**
13. **Boş hâl**

✔ var, ◐ kısmen, ✘ yok, · o pencerede gerekmez. Puanlar görüntülere bakılarak elle verildi.

| Pencere | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | Puan |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `kazan` | ✔ | ✔ | ✔ | ✔ | · | ✔ | ✔ | ✔ | ✔ | ✔ | ◐ | ✔ | · | 10.5/11 |
| `buyuler` | ✔ | ✔ | ✔ | ✔ | ✔ | · | · | ✔ | ✔ | ✔ | ✘ | ✔ | · | 9/10 |
| `menu` | ✘ | ✔ | ✔ | ✔ | · | · | · | · | · | · | ✘ | ✔ | · | 4/6 |
| `dart` | ✘ | ✔ | ✔ | ✔ | · | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | 11/12 |
| `paketler` | ✔ | ✔ | ✔ | ✔ | · | · | · | ✔ | ✔ | ✔ | ✔ | ✔ | · | 9/9 |
| `kampanyalar` | ✘ | ✔ | ✔ | ✔ | · | · | · | ✘ | · | ✔ | ◐ | ✔ | · | 5.5/8 |
| `ilk_alim` | ✔ | ✔ | ✔ | ✔ | · | · | · | ✔ | · | · | ◐ | ✔ | · | 6.5/7 |
| `haftalik` | ✘ | ✔ | ✔ | ✔ | · | · | ✔ | · | · | · | ✔ | ✔ | · | 6/7 |
| `gunluk` | ◐ | ✔ | ✔ | ✔ | · | · | · | · | ✔ | · | ◐ | ✔ | · | 6/7 |
| `gorevler` | ✘ | ✘ | ✘ | ✔ | · | · | · | ✔ | · | · | ✘ | ✔ | · | 3/7 |
| `koleksiyonlar` | ◐ | ✔ | ✔ | ✔ | ✔ | · | ✔ | ✔ | ✔ | · | ◐ | ✔ | · | 9/10 |
| `uretim` | ◐ | ✔ | ✔ | ✔ | · | · | ✔ | ✔ | · | · | ◐ | ✔ | · | 7/8 |
| `adalar` | ✔ | ✔ | ✔ | ✔ | ✔ | · | ✔ | ✔ | ✔ | ✔ | ◐ | ✔ | · | 10.5/11 |
| `ejderha` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | · | · | ✘ | ✘ | · | 0/8 |
| `canavar` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | · | · | ✘ | ✘ | · | 0/8 |
| `binici` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | ✔ | · | ✘ | ✘ | ✘ | 1/10 |
| `ehlilestirme` | ✘ | ✘ | ✘ | ✘ | ✘ | · | ✘ | ✘ | · | · | ✘ | ✘ | ✘ | 0/10 |
| `tapinak` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | ✔ | ✔ | ✘ | ✘ | · | 2/10 |
| `kahramanlar` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | · | ✔ | ✘ | ✘ | · | 1/9 |
| `diriltme` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | · | · | · | ✔ | ✘ | 1/8 |
| `mezarlik` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | · | ✔ | ✘ | ✘ | · | 1/9 |
| `birim_deposu` | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | · | ✘ | · | · | ✘ | ✘ | · | 0/9 |
| `birlikler` | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | · | ✘ | · | ✔ | ✘ | ✘ | · | 1/10 |
| `askere_alma` | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | · | ✘ | ✔ | · | ✘ | ✘ | · | 1/10 |
| `ada` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | · | ✔ | ✘ | ✘ | · | 1/9 |
| `iksirler` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | · | ✔ | ✘ | ✘ | · | 1/9 |
| `zaman` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | ✔ | ✔ | ✘ | ✔ | · | 3/10 |
| `hava` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | · | ✔ | ✘ | ✔ | · | 2/9 |
| `pazar` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | · | ✔ | ✘ | ✔ | · | 2/9 |
| `dost_pazari` | ✘ | ✘ | ✘ | ✘ | ✘ | · | ✘ | ✘ | · | · | ✘ | ✔ | · | 1/9 |
| `ulu_kilise` | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | · | ✘ | · | · | ✘ | ✔ | ✘ | 1/10 |
| `yuvarlak_masa` | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | · | ✘ | · | · | ✘ | ✘ | ✘ | 0/10 |
| `sosyal` | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | · | ✘ | · | ✔ | ✘ | ✘ | ✘ | 1/11 |
| `dost_teklifi` | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | · | ✘ | · | ✘ | ✘ | ✘ | ✘ | 0/11 |
| `teklifler` | ✘ | ✘ | ✘ | ✘ | ✘ | · | · | ✘ | · | · | ✘ | ✘ | · | 0/8 |

Yenilenenlerde kalanlar: Büyü Kitabı, Menü ve Görevler hareketsiz. Seviye atlamada yıldız ve ışık oynuyor, ama askerlerin iki yandan girişi ve yazıların sırayla gelişi (`PopupLevelUp.as`) yok. Menüdeki "FPS sayacı" yazısı ayarlara taşınmalı.

## C. Kalan 22 pencere: nasıl olmalı

Yollar `assets/` altındadır. Sayı, SWF'deki şekil numarasıdır.

### 3. grup: ejderhalar

| Pencere | Özgün | Görsel ve hareket | Olması gereken |
|---|---|---|---|
| `ejderha` | PopupDragonsMC (2694), PopupInactiveNestMC (2037) | `images_new/popupDragonProgress1.swf` … `popupDragonProgress6.swf`, `images_new/dragonNestInactive.jpg` | Ortada yumurta ya da yavru büyük. Her bakımda bir aşama ilerler (1 ve 4'te 11 kare ölçüldü). Altta altı ejderhanın sırası. Kapalı yuva kendi manzarasıyla |
| `canavar` | PopupMonstersMC (2071) | `images_new/popupMonsterProgress1.swf` … `popupMonsterProgress4.swf`, `images_new/monsterNestInactive.jpg` | Aynı düzen, dört canavar |
| `binici` | PopupDragonRidersMC (2713), PopupDragonRiderTrainingMC (1724) | `buildingthumbs/822_dragon_rider1_training.png`, `823_dragon_rider2_training.png`, `824_dragon_rider3_training.png`, `images_new/dragonRiderProgress1.swf` … `dragonRiderProgress3.swf` | Seçimde üç büyük binici. Eğitimde binici haritada duraktan durağa yürür |
| `ehlilestirme` | PopupDragonTamingMC (2056) | Aynı binici portreleri, ejderhanın kendi çizimi | İki yuva, ok, sonuç. Boş yuva gölge. Kazanılan can ve saldırı yazar |
| `tapinak` | PopupBahamutSupremeInvocationTempleMC (1678) | `images_new/BahamutSupremeInvocationTemple.swf` | Ortada zincirli ejderha, çevresinde 12 adım. Bitince zincir kırılır |

### 4. grup: birlikler ve kahramanlar

| Pencere | Özgün | Görsel ve hareket | Olması gereken |
|---|---|---|---|
| `kahramanlar` | PopupHeroesMC (1712) | `buildingthumbs/` içinde sekiz portre: `xena_altar.png`, `princearthur_altar.png`, `ranger_altar.png`, `mago_altar.png`, `valkiria_altar.png`, `wallace_altar.png`, `thor_altar.png`, `arqueroelfo_altar.png` | Yan yana büyük kahramanlar, dokununca değerler ve tek "Çağır" |
| `diriltme` | PopupResurrectHeroes | Aynı portreler, `externalized/popup_elements/popup_graveyard/graveyard_bg.png` (öneri) | Mezarlık havasında kahramanlar. Boşsa küçük pencere |
| `mezarlik` | PopupGraveyardMC (1569) | `externalized/popup_elements/popup_graveyard/graveyard_bg.png` | Sis içinde askerler, altta iksir ve kapasite. İksir değişince sayı büyüyüp küçülür |
| `birim_deposu` | PopupUnitWarehouseMC (2870) | Birliklerin asıl çizimleri | Yuva ızgarası, boş yuvalar görünür, yer satın alma (`buy_warehouse_capacity_single`) |
| `birlikler` | PopupAllUnitsMC (1734) | Birliklerin asıl çizimleri | 128 takım var, tek listede kaybolunuyor. Solda takımlar, sağda seçilen takım büyük. Bitmeye yakın olanlar önde |
| `askere_alma` | PopupRecruitmentMC (2824) | `images_new/recruitprize_556.jpg`, `recruitprize_569.jpg`, `recruitprize_602.jpg`, `recruitprize_603.jpg`, `recruitprize_606.jpg` | Tek ödül büyük resimle, oklarla geçiş, dost yuvaları |

### 5. grup: makineler ve pazarlar

| Pencere | Özgün | Görsel ve hareket | Olması gereken |
|---|---|---|---|
| `ada` | PopupIslandForge | `externalized/IslandForge/bg.jpg`, `externalized/IslandForge/forge_hammer.swf`, `externalized/IslandForge/island_progressbar.swf` | Lavlı ocak, iki ejderha hedefi, malzemeler altta. Çekiç vurunca kıvılcım |
| `iksirler` | PopupKompuGachaMC (2664) | `images_new/kompu_bg.png`, `images_new/wizard_1a.png`, `images_new/wizard_2a.png`, `images_new/wizard_3a.png` | Üç büyücü seçenek olur, iksir çubuğu dolar, büyük ödül sağda |
| `zaman` | PopupSelectTimeMC (2284) | `externalized/PopupHelpTimeMachine/time_machine.png`, `swf/time_machine_anim.swf` | Makine büyük, altı süre altında. Kullanınca kum saati döner |
| `hava` | PopupWeatherMC (2013) | `images_new/CESPED.jpg`, `images_new/DESIERTO.jpg`, `images_new/NIEVE.jpg`, `images_new/MINERAL.jpg`, `images_new/SELVA.jpg`, `images_new/nubes.jpg` | Resim kartın tamamı, seçili olan işaretli. Resimler 180x120, aşırı büyütülmesin |
| `pazar` | PopupMarketMC (2831) | `buildingsprites/mercado_3.swf` (öneri) | Dört tezgâh, kalan takas sayısı |
| `dost_pazari` | PopupSelectResourceMC (2498) | Şeklin kendi çerçeveleri | Dört büyük kaynak, seçilene yeşil işaret |

### 6. grup: dostlar

| Pencere | Özgün | Görsel ve hareket | Olması gereken |
|---|---|---|---|
| `ulu_kilise` | PopupRecruitmentPopulationMC (2792) | `images_new/en/470_maravilla_popup.jpg` (üstteki İngilizce yazı kırpılır) | Kilise büyük, beş kademe yıldız |
| `yuvarlak_masa` | PopupSocialFeedsMC (2264) | Masanın asıl çizimi | 4, 6, 8 dost ödül yolu, sekiz koltuk |
| `sosyal` | PopupSocialBuildingMC (2489) | Kralın portresi şeklin içinde | Kral anlatır, dokuz işçi yuvası |
| `dost_teklifi` | PopupIvoryMC (3130), PopupNightForgeMC (3116), PopupSpecialDayOffer | Şekillerin kendi sahneleri | Kilitli kapı, dört dost yuvası, altta ejderhanın değerleri. Paskalya'nın arka planı arşivde yok |
| `teklifler` | Karşılığı yok | Gittiği pencerenin sahnesi | Menüdeki gibi resimli büyük kutular |

### Dükkân

Kasaba, Savunma, Süsler, Harikalar, Yeni hâlâ kartlı. Kasaba için onaylı tasarım: `Dukkan Kasaba tasarimi.png`. Rafta üretim sayısı yok, yalnız bilgi kartında. Dolu yapılar kararmasın, "Doldu" yazsın.

## D. Godot'ta karşılığı bulunmayan özgün ekranlar

Özgün sınıf adı Godot kodunda ve pencere kodunda arandı. Listedekilerin adı geçmiyor. Başka adla yapılmış olan varsa belirtin.

**Köyde oyuncuya gereken**

- Savunma düzeni: PopUpBattleOptions (`set_strategy`)
- Büyük kuşatma uyarısı: PopupHeavySiege (`start_heavy_siege`), `images_new/dragonsattack.jpg`
- Savaşta büyü: PopupMagic (`use_magic`), GOD-29
- Yapıyı erken açma: PopupUnlockBuilding (`unlock_building`)
- Mezarlık kapasitesi: PopupBuyGraveyardCapacity (`buy_graveyard_capacity`)
- Arazi genişletme kutlaması: PopupExpand
- Koleksiyon tamamlandı: PopUpCollectionComplete
- Kamp temizlendi: PopupEncampment, `images_new/trols.png`, `images_new/human-defeated.png`
- Birlik iyileşmesi: PopupRecover
- Kaybolan hayvan: PopUpLost
- İlk anlatım ve danışman: TutorialPopup, GameShowHostMC (3057)
- Hikâye sayfaları: PopupLore
- Gezgin tüccar: PopupArabicDeals, `images_new/morocco_dealer.png`

**Dünya (yol haritasında G4, sırası gelmemiş)**

- Turnuva: PopupTournament, PopupTournamentRoom, PopupTournamentResults, WeeklyTournamentInfoWindow
- PvP: PopupPvp, PopupPVPFinished, PopupBuyShields, PopupAssaultHistory. Saldırı günlüğünün adı geçiyor, penceresi yok
- Hayatta kalma: PopupSurvival, PopupSurvivalResults
- Komşular ve profil: PopupNeighbors, PopOverVisit, PopupPlayerProfile
- Trol kasabası: PopupRaceSelector, PopupNewTown

**Taşınmaya değmez (öneri)**

Facebook paylaşımı, çapraz tanıtım, mobil hediyeler, yükleme ekranı, arkadaş daveti, yönetici paneli.

## E. Savaş

GOD-13 ve GOD-29 notlarındaki eksiklere ek olarak hazır görseller:

- Sersemleme yıldızları: DizzyStarsEffectMC (3001), 47 kare
- Yerdeki kan izi: BloodPuddleMC (2888), 50 kare
- Patlama dalgası ve duman: DummyShockWaveMC (2878), DummySmokeMC (3309)
- Büyü parçacıkları: `swf/20131010_magicParticles.swf`
- Patlamalar: `fx/b.explosion.swf` ve öteki `fx/b.*.swf`
- Kalkan ve kubbe: `swf/shieldEnabled.swf`, `swf/blue_dome.swf`

## F. Ses

Yol haritasında G5. Hazır olanlar:

- Müzik: `music/` altında 7 parça (köy, savaş, gemi, saldırı, görev, trol, hayatta kalma)
- Efekt: `swf/120608_dynamic.swf` içinde 35 ses (düğme, seviye atlama, toplama, kılıç, ok, top, inşaat, ölüm...)
- Özgünde efekt ses düzeyi 0,25. Ayarlarda müzik ve efekt ayrı kapanır.

## G. Sıra ve kabul

1. A bölümündeki hatalar, GOD-03 ile birlikte
2. Dükkânın Kasaba bölümü
3. 3. grup, sonra 4, 5 ve 6. gruplar
4. Dükkânın öteki bölümleri
5. D bölümünün köy listesi, savaş efektleri, ses
6. Dünya ekranları

Bir pencere şunlar tamamlanmadan "bitti" sayılmaz:

- Özgün şekli resme çevrilip bakıldı. Özgün sınıftaki `play`, `gotoAndPlay`, `TweenMax`, `TweenLite` ve `.swf` satırlarının her biri karşılandı ya da neden alınmadığı yazıldı.
- Boş, dolu, kilitli ve parası yetmeyen hâli açıldı. Düğmesine gerçekten basıldı, kayıt doğrulandı.
- 13 maddede ✘ kalmadı.
- `dene denetim` dört ekran boyunda sıfır verdi.
- Özgünle yan yana görüntü ve hareketler için kısa video gönderildi.

Kurallara, fiyatlara ve kayıtlara dokunulmaz.

## Sınırlar

- Gerçek tablette denenmedi. Kare hızı ekran kartsız makinede ölçülemez.
- Özgün oyun Flash'ta oynanmadı. Canlandırmalar karelere çevrilip bakıldı.
- Görev adaları ve trol köyü bu turda açılmadı.
- `images_new/popupDragonProgress*.swf`, `popupMonsterProgress*.swf` ve `dragonRiderProgress*.swf` dosyalarının hepsi değil, birer ikişer örneği açıldı.
- Komut sayısı, komut adının Godot ve pencere kodunda geçmesine bakılarak bulundu.
