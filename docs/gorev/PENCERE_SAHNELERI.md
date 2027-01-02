# Pencere sahneleri: özgün tasarım eşleşmesi

Kaynak: `SocialEmpires1.4.07sec.swf` (FFDec ile açıldı) ve AcidCaos arşivindeki `assets/`.
Karşılaştırılan kod: `claude/nifty-turing-e7zrrw` dalı, `c6ea768`.

## Ana bulgu

- 35 sunucu penceresinin 5'i kendi düzeninde: `gunluk`, `gorevler`, `koleksiyonlar`, `uretim`, `adalar`. Dükkân, depo ve ada sonu da yeni düzende, ama onlar sunucu penceresi değil.
- Kalan 30'u aynı beyaz kartla çiziliyor.
- `oyun/pencereler*.py` her pencerenin özgün sınıfını zaten yazıyor (`PopupDarts`, `PopupSoulMixer`...). Kuralı oradan okunmuş, **görünüşü okunmamış**.

## Kurallar

1. Bir pencereye başlamadan önce SWF'deki sembolünü resme çevir ve bak. Yerleşim fikri oradan gelsin.
2. Birebir kopya değil: metin Türkçe ve kısa, dokunma alanı en az 48 dp, resim büyük.
3. Resme gömülü İngilizce yazı varsa o kısmı kullanma veya kırp.
4. Yeni figür çizme. Beyaz zeminli resmi beyaz zeminsiz göster.
5. Kurallara, fiyatlara ve kayıtlara dokunma.

## Pencereler

Sembol numarası SWF'deki karakter numarasıdır. Yollar `assets/` altındadır.
"Yalnız yerleşim": özgün pencerede ayrı bir sahne resmi bulunmadı, sembolün yerleşimi kullanılır.

| Pencere | Özgün sınıf (sembol) | Kullanılacak görsel | Ne olmalı |
|---|---|---|---|
| `dart` | PopupDartsMC (978), DartTargetMC (3219) | Semboldeki balonlar, tahta ve ok | 5x5 balon tahtası. Balona dokununca patlar. Altta altı ödül ve ek ödül |
| `kazan` | PopupSoulMixerMC (3727) | `externalized/SoulMixer/SoulMixer-background.jpg`, `SoulMixer_fx_smoke_2.swf` | İki yuva, seçim pencere içinde |
| `buyuler` | PopupWizardryMC (2673), PopupBuyManaMC (1915) | `images_new/llibre.png`, `magic_*.jpg`, `prev_magic_*.jpg`, `mago_altar.png` | Açık kitap, solda liste, sağda büyü |
| `paketler` | PopupShowPackMC (2030), PopupOpenPack | `externalized/UnitPacks/bg.jpg`, `frame.png`, `openPackAnimation.swf`, `openPackAnimationF.swf`, `rayDragonPack.swf` | Tek paket büyük, oklarla geçiş, açılış canlandırması |
| `kampanyalar` | PopupSuperMisteryBoxMC (1817), PopupMisteryMC (2108), PopupGetPackMC (2544) | Semboldeki sandık grupları | Üstte çıkabilecekler, altta 1, 2, 4 sandık |
| `ada` | PopupIslandForge | `externalized/IslandForge/bg.jpg`, `forge_hammer.swf`, `island_progressbar.swf` | Lavlı ocak, çekiç, ilerleme çubuğu |
| `ejderha` | PopupDragonsMC (2694), PopupInactiveNestMC (2037) | `images_new/dragonNestInactive.jpg`, `help_dragon_nest.jpg` | Büyük yavru, bakım yolu, altta ejderha sırası |
| `canavar` | PopupMonstersMC (2071) | `images_new/monsterNestInactive.jpg` | Ejderha yuvasıyla aynı düzen, kendi sahnesi |
| `binici` | PopupDragonRidersMC (2713), PopupDragonRiderTrainingMC (1724) | Sembol | Üç büyük binici, altında uyan ejderhalar |
| `ehlilestirme` | PopupDragonTamingMC (2056) | Semboldeki gölgeler | Binici + ejderha = sonuç, kazanılan değerlerle |
| `tapinak` | PopupBahamutSupremeInvocationTempleMC (1678) | `BahamutSupremeInvocationTemple.swf` (sınıf bunu yüklüyor, dosyanın varlığını denetle) | Ortada tapınak, çevresinde 12 adım |
| `kahramanlar` | PopupHeroesMC (1712), InfoHeroMC (1708), SiluetaHeroeMC (1710) | Sembol, kahramanların kendi çizimleri | Yan yana büyük kartlar, kilitliler gölge |
| `diriltme` | PopupResurrectHeroes | Kahraman düzeni; `graveyard_bg.png` öneridir | Kahraman kartları, mezarlık havasında |
| `mezarlik` | PopupGraveyardMC (1569) | `externalized/popup_elements/popup_graveyard/graveyard_bg.png` | Sisli mezarlık, altta iksir sayısı ve kapasite |
| `birim_deposu` | PopupUnitWarehouseMC (2870) | Yalnız yerleşim | Birlik ızgarası, dolu ve boş yer sayısı, boş yuvalar görünür |
| `birlikler` | PopupAllUnitsMC (1734) | Birlik resimleri | Takımın tamamı büyük, eksikler gölge, altta genel yüzde |
| `askere_alma` | PopupRecruitmentMC (2824) | `images_new/recruitprize_556, 569, 602, 603, 606.jpg` | Tek ödül büyük resimle, oklarla geçiş, dost yuvaları |
| `ulu_kilise` | PopupRecruitmentPopulationMC (2792) | `images_new/en/470_maravilla_popup.jpg` (üst yazı İngilizce, kırp) | Kilise resmi, beş kademeli yıldız |
| `yuvarlak_masa` | PopupSocialFeedsMC (2264) | Sembol | 4, 6, 8 dost ödül yolu, kalan süre |
| `sosyal` | PopupSocialBuildingMC (2489) | Semboldeki kral portresi | Kral anlatır, çalışan yuvaları |
| `dost_pazari` | PopupSelectResourceMC (2498) | Semboldeki çerçeveler | Dört büyük kaynak, seçilene onay işareti |
| `pazar` | PopupMarketMC (2831), ButtonMarketMC (3520) | Yalnız yerleşim. `mercado_3` yapı çizimi öneridir | Dört takas tezgâhı |
| `zaman` | PopupSelectTimeMC (2284) | `externalized/PopupHelpTimeMachine/time_machine.png` | Üstte makine, altta süreler |
| `hava` | PopupWeatherMC (2013) | `images_new/CESPED, DESIERTO, NIEVE, MINERAL, SELVA, nubes.jpg` (180x120) | Resim kartın tamamı, şu anki işaretli |
| `iksirler` | PopupKompuGachaMC (2664) | `images_new/kompu_bg.png`, `wizard_1a, 2a, 3a.png` | Üç büyücü seçeneği, iksir çubuğu, büyük ödül |
| `ilk_alim` | PopupFirstBuyMC (2176) | Semboldeki sandık ve üç yumurta (yazılar ayrı) | Sandık sahnesi, süre, tek düğme |
| `haftalik` | MondayBonusPopUpAsset (506) | Semboldeki üç hediye kutusu | Üç kutudan birini seç |
| `dost_teklifi` | PopupSpecialDayOffer | `popup_easter_bg.png` sınıfta geçiyor, arşivde bulunamadı | Teklif yoksa küçük pencere |
| `menu` | Özgün karşılığı yok | `quest_siege`, `quest_treasure`, `alert_allies`, `tournament_weekly_gold`, `help_dragon_nest`, `TESORO` (öneri) | Resimli altı büyük kutu |
| `teklifler` | Özgün karşılığı yok | Gittiği pencerenin kendi sahnesi (öneri) | Resimli kutular |

## Sunucu penceresi olmayanlar

| Ekran | Özgün | Görsel | Bugün |
|---|---|---|---|
| Seviye atlama | PopupLevelUpMC (83) | `externalized/PopupLevelUp/background.png` (yarı saydam), `unit_left_1..6`, `unit_right_1..6` | `koy.gd` genel soru penceresi açıyor |
| Arazi genişletme | PopupExpandMC (2719) | Semboldeki ızgara ve oklar | `koy.gd` genel soru penceresi açıyor |
| Görev ve sefer sonu | PopupQuestFinishedMC (2541) | `boss2_end`, `victoryYETI`, `win-golem`, `rockdriller_win`, `dragonmuerto` | Her adada aynı sandık |
| Adalar haritası | PopupQuestsManagerMC (708) | `quests_manager_img_1..7.jpg` | Yalnız birincisi kullanılıyor |
| Sefer girişi | PopupLoadingQuestMC (1863) | `images_new/quest_*.jpg` | Her görevin kendi resmi kullanılmıyor |

## Henüz Godot'ta olmayan dünya ekranları

Yol haritasında G4 aşamasında, yani unutulmuş değil, sırası gelmemiş. Başlarken şunlara bakılsın:

- Turnuva: PopupTournamentMC (2607), `tournament_friends`, `tournament_weekly_gold`, `tournament_weekly_cash`
- PvP: PopupPvpMC (2617), `popup_pvp/pvp_bg.png`, `red_shield.png`
- Kalkan: PopupBuyShieldsMC (3015), `PopupBuyShields/background.png`
- Saldırı günlüğü: PopupAttackLogMC (2302), `attack_log_bg.png`
- Hayatta kalma: PopupSurvivalMC (2591), `SURVIVAL_*.jpg`
- Oyuncu profili ve rütbeler: PopupPlayerProfileMC (2783)
- Savunma düzeni: PopUpBattleOptionsMC (2006)
- Haberler: PopupNewsMC (2244)

## Sıra

1. `kazan`, `buyuler`, `menu`, seviye atlama ("Pencereler ornegi.png" resmine göre)
2. `dart`, `ilk_alim`, `paketler`, `kampanyalar`, `haftalik`
3. `ejderha`, `canavar`, `binici`, `ehlilestirme`, `tapinak`
4. `kahramanlar`, `diriltme`, `mezarlik`, `birim_deposu`, `birlikler`, `askere_alma`
5. `ada`, `iksirler`, `zaman`, `hava`, `pazar`, `dost_pazari`
6. `ulu_kilise`, `yuvarlak_masa`, `sosyal`, `teklifler`, `dost_teklifi`
7. Arazi genişletme, sefer girişi ve sonu, ada haritaları

Her grup bittiğinde: boş, dolu ve kilitli hâliyle tablet boyunda görüntü, özgün sembolle yan yana. Onay gelmeden sonraki gruba geçilmez.

## Bu incelemenin sınırı

- Semboller durağan resim olarak alındı. Kodun çalışırken eklediği resimler boş kutu görünür.
- Oyun çalıştırılmadı, canlandırma dosyaları oynatılmadı.
- "Kullanılmıyor" sonucu `godot/` ve `oyun/` içinde dosya adı aranarak çıkarıldı.
- `UnitPacks/bg.jpg` bugün başka pencerelerde zemin dokusu olarak kullanılıyor, Birlik Paketleri penceresinde kullanılmıyor.
