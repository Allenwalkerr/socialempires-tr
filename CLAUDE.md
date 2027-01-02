# Social Empires Türkçe: çalışma kuralları

## Görseller: yalnızca oyunun kendi resimleri

Sayfaya ya da oyuna **kendi ürettiğin hiçbir görsel girmez**: çizim, SVG
illüstrasyon, yapay zekâyla üretilmiş resim, emoji ya da CSS ile çizilmiş
figür (güneş, bulut, karakter, simge...) yok. Oyunun ruhunu bozar.
Gerekirse en fazla **oyunun kendi görselleri** kullanılır: oyun varlıkları
(`/default01.static.socialpointgames.com/static/socialempires/...`, ör.
`images_new/`, `externalized/`, `buildingthumbs/`) ve depodaki
`templates/img/` resimleri. Bunlar da yeniden çizilmez, olduğu gibi kullanılır.
İstisna (sahibi, 2 Ocak 2027): Godot dükkânının tentesi, rafı ve kart zemini sade çizilebilir.
İstisna (sahibi, 1 Ocak 2027): mobil uygulamada **yalnızca haritaya** ışık, gölge ve parçacık efekti. Yeni figür
yine yok; menü ve yazıların rengi değişmez.

## Kararlar

- Oyun görsellerindeki İngilizce yazılar (BUILD, TRAIN, ADD ALLY, haber
  afişleri) yeniden çizilmez.
- Sunucu tek kişilik ve çevrimdışı. Çok oyunculu özellik eklenmez.
- Günlük ödül yalnızca oyunun kendi günlük ödülüdür; sayfada ayrı bir
  hediye sistemi yoktur.

## Commit ve PR metinleri

- Commit mesajlarına, PR açıklamalarına ve depo dosyalarına model adı ya da etiketi (ör. "Claude Opus",
  `Co-Authored-By: Claude ...`) **yazılmaz**. Sahibi istemedi (30 Ekim 2026).

## Geliştirme

- Testler: `python -m unittest discover -s tests`
- Tarayıcı JS testleri: `node --test tests/js/*.test.js`
- Ayrıntılar: `docs/GELISTIRME.md`, yol haritası durumu: `docs/YOL_HARITASI_DURUM.md`
- Yeni konteynerde testlerden önce: `pip install -q --ignore-installed blinker -r requirements-test.txt`
- Testin gücü ölçülür (`docs/TEST_OLCUMU.md`): yeni test, koruduğu kod bozulunca düşmeli; beklenen değerin
  kaynağı (istemci bayt kodu, belge, değişmez) yazılır, uygulamanın kendi çıktısı beklenen değer yapılmaz.

## Görev kitabı ve devir notu

İşler sonradan denetlenebilsin diye kitap gibi tutulur (`lahmacunveayran/Lyraska` ile aynı yöntem):

- Her oturumun başında `docs/gorev/DEVIR.md` (güncel durum) ve `docs/gorev/00-CEKIRDEK.md` okunur, `python
  araclar/bulgular.py` çalıştırılır (açık işler). Toplamı 40 KB'ı geçmez (`tests/test_gorev.py`); fazlası oturumu yavaşlatır.
- Sorun çıkınca önce `docs/gorev/SORUN_COZUM.md`'de aranır (baştan sona okunmaz). Karşılaşılan ya da çözülen her ortam, araç ve çalışma sorunu `docs/gorev/SORUN_COZUM.md`'ye yazılır.
- Teknik ölçüt ve iş sırası: `docs/MUHENDISLIK_STANDARDI.md`; oyuncunun gözünden ölçüt: `docs/KALITE.md`.
- 1.4.07'ye tam geçiş kararlaştırıldı (KAR-08); aşamalar ve kabul kapıları `docs/YOL_HARITASI_1407.md`.
- Bulunan, düzeltilen, çürütülen ya da karara bağlanan her şey `BULGULAR.json`'a kanıtı ve işaretiyle
  (✔ çalıştırıldı, ◐ dolaylı, ? doğrulanmadı) yazılır; maddeler silinmez. Kapanan madde `python araclar/bulgular.py
  --arsivle` ile `BULGULAR-ARSIV.json`'a geçer; eski işlerde arama: `--ara <kelime>`. `tests/test_gorev.py` ikisini de denetler.
- Her PR `docs/gorev/DEVIR.md`'yi günceller (tek güncel devir notu, üstüne yazılır); oturum sonunda yapılanlar
  `docs/devlog/YYYY-AA-GG.md`'ye yazılır (aynı gün ikinci oturumsa `-2`).
