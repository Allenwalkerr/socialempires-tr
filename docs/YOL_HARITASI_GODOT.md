# Yol haritası: oyunun tamamını Godot'a geçirmek

Karar (sahibi, 1 Ocak 2027): "Onay VERİYORUM. Projenin tamamını Godota geçir. Oyun hem akıcı hem de 120 FPSydi."
Deneme APK'sı sahibinin tabletinde açıldı, akıcıydı ve 120 FPS gösterdi (sahibinin gözlemi; tablet modeli yazılmadı).

İşaretler: ✔ ölçüldü, ◐ dolaylı, ? bilinmiyor.

## Ölçülen iş boyu

| Ne | Sayı |
|---|---|
| ✔ İstemcinin (1.4.07) yöntem sayısı, bütün sınıflar; kütüphaneler ve çizim sınıfları dahil | 16.529 |
| ✔ Adında "popup" geçen sınıf (pencere ve parçaları) | 290 |
| ✔ İstemcinin sunucuya gönderdiği komut | 158 |
| ✔ Eşya: yapı / birlik | 1.008 / 579 |
| ✔ Ayrı çizim adı; SWF'si aynı adla bulunan / bulunmayan | 1.474; 1.378 / 96 |
| ✔ Denemede dönüştürülen çizim türü | 67 |
| ✔ Görev; görev ve sefer haritası | 228; 35 |

## Nasıl kurulur

- **Sunucu ve kayıt aynı kalır.** Godot, Ruffle istemcisinin yerine geçer: aynı kaydı okur, aynı 158 komutu gönderir. Böylece köy
  taşınmaz, yedekler geçerli kalır, sunucunun sınamaları korunur.
- **Tek uygulama.** Python sunucusu bugünkü gibi uygulamanın ana sürecinde çalışır, internet istemez. Godot ekranı ayrı süreçtir
  (bir süreçte yalnızca bir kez açılabilir); ana sürece bir servisle bağlanır, böylece Android sunucuyu uyutmaz.
- **Oyunun kendi çizimleri, olduğu gibi.** SWF'ler cihazda, ilk gerektiğinde Python ile çevrilir ve saklanır (`oyun/cizim.py`,
  `oyun/cizim_boya.py`, `oyun/godot.py`). Dönüştürülemeyen çizim gizlenmez, listelenir. Oyun dosyaları depoya ve APK'ya konmaz.
- **Kurallar tahmin edilmez.** Her formül istemcinin bayt kodundan okunur, `docs/inceleme/1407-formuller.md` ile karşılaştırılır.
- **Ruffle sürümü silinmez.** Son aşama geçilene kadar oynanan oyun odur. Yeni Çağ kuralları bu geçişe karışmaz.

## Aşamalar

Her aşama ayrı PR'dır, tablette denenecek bir APK ile biter; kapısı geçmeden sonrakine geçilmez.

| Aşama | İçerik | Kapı |
|---|---|---|
| **G1 Kendi köyün** | Sunucu ile Godot tek APK'da; kayıttan köy açılır; bütün çizimleri dönüştüren hat, ihtiyaç oldukça yükleme | Üç farklı kayıtta yer, boy, sıra farkı 0; dönüşmeyenlerin listesi; tablette FPS, bellek, açılış süresi |
| **G2 Köyü yönetmek** | Kaynak toplama, kurma, taşıma, satma, yükseltme, mağaza, asker basma, üst çubuk | Aynı işlem Ruffle'da ve Godot'ta yapılınca kayıt aynı; eksik komut 0 |
| **G3 Savaş** | Birlik yapay zekâsı, hasar, menzil, büyü, kamplar, görev adaları | Aynı başlangıçla hasar ve ödül formülleri eşit |
| **G4 Dünya** | Harita, komşular, bot saldırıları, seferler, turnuva, PvP ekranları | Her ekranın komutları eşit |
| **G5 Kalan pencereler** | Görev, koleksiyon, ejderha, ruh kazanı, mezarlık, ada ocağı, günlük ödül, eğitim, ses ve müzik | Pencere listesinin hepsi ya var ya gerekçeli |
| **G6 Değişim** | Uzun oynama, kayıt dayanıklılığı, yükseltme, imza | Sahibinin "tamam"ı; ancak sonra Ruffle kalkar |

## Bilinen riskler

1. ✔ **Boyut** (G1'de çözüldü): çizimler APK'ya girmiyor; köyün gerektirdikleri çevriliyor. 1.589 dosyanın hepsi çevrilirse
   diskte 2,4 GB tutar, bu yüzden yalnızca kullanılanlar saklanır. ? Tablette ilk açılışın süresi ölçülmedi.
2. ? **Savaş.** İstemcideki savaş ve birlik davranışı en karmaşık kısımdır; birebirlik ancak ölçülerek söylenebilir.
3. ✔ Animasyonlar artık SWF'nin zaman çizelgesinden; 1.589 dosyanın 1.588'i çevrildi. Eksikler: GOD-03.
4. Süre tahmini yok: G1 ölçülmeden verilecek sayı uydurma olur.
