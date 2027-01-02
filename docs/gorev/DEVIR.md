# Devir notu: bugünkü durum

Güncelleme: 2 Ocak 2027. Durum ve sıradaki adım **yalnızca burada** tutulur; her PR bu dosyayı günceller, eskisinin üstüne
yazar. Yapılanların günlüğü `docs/devlog/`'da, maddelerin kanıtı `BULGULAR.json`'dadır.

## Durum

- **Oyun Godot'a geçiyor** (KAR-42, sahibinin onayı 1.1.2027). Yol haritası ve kapılar: `docs/YOL_HARITASI_GODOT.md`. Ruffle
  sürümü G6'ya kadar silinmez, oynanan oyun odur.
- #100, #101, #102 ve #103 birleşti; açık PR yok. B1'in son adımı sahibinde: imza anahtarını GitHub'a eklemek (`ANDROID.md`).
- G1 bu dalda (`claude/nifty-turing-e7zrrw`): köy kayıttan açılıyor (GOD-01), çizimleri cihazdaki sunucu çeviriyor (GOD-02).
  Ana ekrandaki "Godot" düğmesiyle açılır; gezme, toplama, taşıma, çevirme, depoya kaldırma, yükseltme, dükkân, depo ve asker
  eğitimi, birlik yürütme (GOD-11), köy savaşı (GOD-13), kaynak kesme, kapı, arazi açma ve seviye atlama (GOD-14), görevler, koleksiyonlar,
  günlük ödül ve üretim seçimi (GOD-15), yapıların kendi pencereleri (GOD-16), teklifler (GOD-17) var.
- Günlük ödül ve görevler sahibinin örnek resmine göre düzenlendi ve onaylandı (GOD-18). Koleksiyon ve üretim (GOD-19) de onaylandı,
  dükkân ve depo yapıldı (GOD-20). Kalan pencereler (pazar, teklifler, yapı pencereleri) eski kartlarla; sıra önce görev adalarında.
- Son yayımlanan APK'lar geçici anahtarla imzalı: yenisini kurmak için eskisi kaldırılır, önce köy yedeklenir.

## Sıradaki adım

0. Esas belge `TAM_DENETIM.md` (sahibi, 2.1.2027; `PENCERE_SAHNELERI.md` yerine). Sıra: A'daki 9 hata → dükkânın Kasaba bölümü
   (`tasarim/dukkan-kasaba.jpg`) → 3. grup (ejderha, canavar, binici, ehlileştirme, tapınak). **Her adımda görüntü ve kısa video gönderilir, onay
   beklenir**; G bölümü tamamlanmadan "bitti" denmez. 9 hatanın kodu yazıldı, sahibine henüz gösterilmedi. Kalanı: (a) bütün çizimlerin
   `oyun/pisir.py` taraması yarım kaldı (süre ve hata), (b) `dene denetim` dört ekran boyunda, (c) yeni testlere mutasyon, (d) kısa video
   (`dene film`, `--write-movie`), yan yana resim, (e) BULGULAR kayıtları (GOD-35'ten) ve GOD-03, (f) tablette süre. Açık: GOD-24, 29, 32, 33;
   görev adalarının öbür türleri ve `tests/test_adalar.py`.
1. G1'in kapısı: tablette FPS, bellek, ilk ve ikinci açılış süresi (sahibinin cihazı gerekir).
2. Sahibi her şey taşınınca bakacak (1.1.2027): sıra G2'nin kalanı (işçili tarla, kapı ölçümü), G3'ün kalanı (GOD-13 notu), G4 dünya, G5 pencereler, G6 geçiş. Gündüz/gece ışığı denemede hazır (`claude/godot-deneme`).
3. Android koşusu 53194858653 (3c0f37f) iki kolda geçti. Sonraki koşu elle başlatılır (PR yok); dükkân, eğitim, birlik, savaş ve
   pencereler (GOD-09…20) Android'de henüz görülmedi. G4'ün ada tablosu hazır: `config/adalar.json`.
4. Belge işleri (kod yok, sahibinin isteği): oynanış incelemesi, hikâyenin doğrulanması, biyomlar; sözleri
   `claude/godot-deneme` dalında `godot-deneme/SIRADA.md`.

Mühendislik standardının kalan maddeleri (B4, efektler, B3) Ruffle istemcisi içindi; Godot geçişi B4 ile efektlerin yerini
alır, B3 sırasını korur.

Sahibinin kararını bekleyenler: DNT-81…83, 86, 87; eski `android/` uygulamasının kaldırılması.

## Bir sonraki oturum bilsin

- Bilinen kırmızı denetim yok: düşen iş gerçek hatadır, nedeni aranır. `inceleme` yeşil görünse de sır eklenene dek inceleme
  YAPILMIYOR. adb bağlantısının neden koptuğu bilinmiyor (S-108); sınama o durumda bir kez yinelenir.
- Godot'u bilgisayarda açmak: `godot/` projesi, `-- sunucu=<adres> cerez=<session=...> dene resim <dosya> <x> <y> <ölçek>`
  (`godot/betik/dene.gd`). Uygulamaya girecek paket: `python araclar/godot_paketi.py <Godot 4.8>`.
- İlk iş `git config user.name` denetimi (S-65). Commit, testin sonucuna bağlanır (S-69).
- Oyunu telefon olmadan oynatmak: `mobil/masaustu`, `egitim.sh`.
- `oyun/pencereler_teklif.py`: kazan, paketler, teklifler, ada, hava durumu (GOD-17). İstemcinin attığı zarları sunucu atar: düğme
  `sunucu_isi` yollar, `godot._sunucu_islerini_cevir` onu istemcinin komutlarına çevirir.
- Pencere düğmeleri yalnız testle değil, motorda basılarak denenir: `dene odul` (S-120). Çıkan birlikler yanıttaki ya da düğmedeki `cikan` listesinden gösterilir.
