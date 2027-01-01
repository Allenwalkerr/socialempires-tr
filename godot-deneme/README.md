# Godot denemesi

"Bu oyun Godot'ta nasıl görünür ve hissettirir?" sorusunun cevabı: oyunun kendi çizimleriyle tek bir köy, kaydırma,
yakınlaştırma, yürüyen birimler, günün dört vakti, ışık ve gölge. **Tam oyun değildir**: savaş, mağaza, kayıt ve sunucu
yoktur. Ana oyunun hiçbir dosyasına dokunmaz; paket kimliği ayrıdır (`io.github.lahmacunveayran.segodotdeneme`).

Motor: Godot 4.8 (kararlı sürüm), Compatibility (OpenGL ES 3) çizici.

## Oyunun çizimleri burada yok

`varlik/` klasörü depoya girmez. Çizimler yeniden çizilmez; oyunun kendisi açılır, sahnedeki her çizim Ruffle'a tek tek
saydam resim olarak çizdirilir. Yer, boyut ve öndelik sırası da aynı sahneden okunur. Pencere ve alev ışıklarının yeri
(`arac/isiklar.json`) elle işaretlenmiştir; ışık yalnızca parlaklıktır, yeni figür değildir.

## Başka bir köyle yeniden yapmak

1. Ruffle'ın `f6e1b2d` sürümünü `arac/ruffle/` altına indir, `arac/ruffle.patch`'i uygula, `arac/dokum` içinde
   `cargo build --release`.
2. `export SE_DENEME=<boş bir klasör>`; depodaki sunucuyu `SE_KAYIT_DIZINI=$SE_DENEME/kayit` ile 5071 kapısında aç.
3. `python arac/kur.py <köy> <boş kayıt> <kimlik>`, sonra sunucuyu yeniden başlat. `<köy>`: `villages/*.json`,
   `*.save.json` ya da uygulamanın verdiği `*.seyedek.json`. Asıl dosya değişmez.
4. `python arac/cikar.py <kimlik> <döküm>`
5. `python arac/adlar.py > adlar.json` ve `python arac/hazirla.py <döküm> <köy> adlar.json`. Dönüşmeyen çizim varsa
   adıyla yazar. Yeni köyde `isiklar.json`'da olmayan yapılar gece ışıksız kalır.
6. `godot --headless --path . --import`, sonra `godot --headless --path . --export-release Android cikti/se-godot-deneme.apk`.
   İmza anahtarı `GODOT_ANDROID_KEYSTORE_RELEASE_*` ortam değişkenleriyle verilir, depoya girmez.

## Masaüstünde bakmak ve denetlemek

- `godot --path . -- resim <dosya.png> <Gündüz|Sabah|Gün batımı|Gece> <efekt 0|1> <x> <y> <ölçek>`
- `godot --path . -- secme`: her yapıya görünen bir noktasından dokunur, doğru yapı seçiliyor mu bakar.
- `godot --path . --fixed-fps 30 -- jest`: kaydırma, iki parmak, sınırlar, düğmeler ve etiket; gerçek dokunma olaylarıyla.
  `SE_EKRAN=<dpi>,<sol>,<üst>,<sağ>,<alt>` çentikli telefonu taklit eder.
- `godot --path . --fixed-fps 30 -- birim <sn>`: birlikler duvardan geçiyor mu, yönü ve öndelik sırası doğru mu.
- `godot --path . -- olcum`: çizim çağrısı, piksel başına kat, betik süresi, doku belleği ve açılış süresi. Buradaki gpu/kare
  süresi bilgisayarındır, tableti söylemez.
- `godot --path . --fixed-fps 30 --write-movie film.avi -- film 0.62`: filmi gerçek dokunma olaylarıyla çeker. Filmdeki
  FPS sayısı çekim hızıdır, tabletin hızı değildir.

## Doku belleği

Çizim sayfaları ve zemin ekran kartına sıkıştırılmış gider (`hazirla.py` içindeki `SIKI`: tablette ASTC 4x4, bilgisayarda
BPTC): 389 MB yerine 112 MB. Kayıplıdır; ekranda ortalama fark 255'te 0,2-1,6'dır. Kayıpsıza dönmek için `sayfa` ve `zemin`
satırlarındaki `ithal(...)` çağrılarını kaldırıp yeniden üretmek yeter.

## Bilerek dışarıda bırakılanlar

- Oyunun açılışta gönderdiği baskın dalgası (27 trol): savaş yok.
- Binaların üstündeki 3 "topla" simgesi: ekonomi yok.
- Ses.
