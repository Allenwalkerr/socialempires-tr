# Kaldığımız yer (1 Ocak 2027)

Durum işaretleri: ✔ çalıştırıldı, ◐ dolaylı, ? doğrulanmadı.

- ✔ 402 köy eşyasının hepsi kondu, 67 çizim türünün hepsi dönüştü, öndelik sırası farkı 0. Ruffle resmiyle kayma 0 piksel
  (`villages/Arthur32.json`; kalan fark animasyon karesi ve çıkarılan "topla" simgeleri).
- ✔ Masaüstünde: kaydırma, iki parmak, seçme, dört vakit, efekt düğmesi.
- ✔ Bütün köy (3900x2200, ölçek 0,7) yeni bir Ruffle resmiyle karşılaştırıldı: 343 yapının yeri, boyu, sırası aynı, kayma 0 piksel.
- ✔ Seçilemeyen 8-9 yapı hata değil: önlerindeki yapıların arkasında tamamen ya da birkaç piksel dışında örtülüler (7-8 Beyaz Çiçekler, 1 Sur IV).
- ✔ Birlikler oyunun kendi hızında yürür (`IsoUnit/updateMove`); duvardan geçme 0, yapıyla sıra hatası 0. Birlikler yalnız
  sıraları değişince yeniden sıralanır; iki birliğin yanlış sırası 60 sn'de 10'dan 0'a indi. Hız kazancı yok (0,127 ms/kare, önce 0,100).
- ✔ `jest` denetimi 1280x800, 2560x1600, 1920x1200 ve çentikli 2400x1080'de hatasız.
- Bilinen: gövdesi hareket eden çok büyük birlikler (ejderha) tek kareye göre sıralanır.
- ✔ APK derlendi, imzalandı, Android 11 emülatörüne kuruldu ve açıldı.
- ✔ Kırmızı köyün nedeni bulundu: Android 11 emülatöründe `fragment()` malzemenin sayı bloğu yerine tuval matrisini okuyor.
  Önceki tahmin (`vec3`+`float` dizilişi) yanlıştı; dörtlü gruplar kırmızıyı efektleri kapatarak gizlemişti (gece de gündüz
  gibiydi). Sayılar artık genel ayar, `vertex()`'te okunuyor. Emülatörde görüldü: bulut, sabah, gün batımı, gece, pencereler.
- ✔ Gece yere düşen ışık: ekran yeri de `vertex()`'te hesaplanınca emülatörde göründü (`SCREEN_UV` da aynı bloktan geliyordu).
- ✔ Birleşik sürüm emülatörde: dört vakit, kaydırma, efekt düğmesi, kaleyi seçme (kenar ve ad), boşa dokununca bırakma.
  Seçme yük altındaki ilk denemede olmadı; büyük olasılıkla dokunma 500 ms sınırını aştı.
- ✔ Sahibinin tabletinde açıldı: akıcı, 120 FPS (sahibinin gözlemi, 1 Ocak 2027). ? Isınma ve bellek bilinmiyor; emülatörde iki parmak,
  ekran döndürme ve simge görülmedi.
- ? Sıkıştırılmış dokular (ASTC) sahibinin tabletinde kullanılıp kullanılmadığı bilinmiyor; desteklemeyen aygıtta açılış yavaş, bellek ~390 MB olur.

## Sıradaki adım

1. Geçişin ilk aşaması G1: `docs/YOL_HARITASI_GODOT.md`.
2. Sıradaki istekler ve sınırları: `SIRADA.md`. Kurallar sahibi onaylamadan kodlanmaz.

Emülatör: yerelde KVM yok, `emulator -accel off`; IPv6 olmadığı için `ADB_SERVER_SOCKET=localabstract:adbgd` ve
`adb connect 127.0.0.1:5555`. Açılış 3 dk. `golge/` altında `fragment()` içinde dokudan başka `uniform` ya da `SCREEN_UV` kullanılmaz.
