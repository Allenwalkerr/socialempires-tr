# Kaldığımız yer (1 Ocak 2027)

Durum işaretleri: ✔ çalıştırıldı, ◐ dolaylı, ? doğrulanmadı.

- ✔ 402 köy eşyasının hepsi kondu, 67 çizim türünün hepsi dönüştü, öndelik sırası farkı 0. Ruffle resmiyle kayma 0 piksel
  (`villages/Arthur32.json`; kalan fark animasyon karesi ve çıkarılan "topla" simgeleri).
- ✔ Masaüstünde: kaydırma, iki parmak, seçme (343 yapının 334'ü; kalan 9'u örtülü/küçük, incelenmedi), dört vakit, efekt düğmesi.
- ✔ APK derlendi, imzalandı, Android 11 emülatörüne kuruldu ve açıldı.
- ✔ Kırmızı köyün nedeni bulundu: Android 11 emülatöründe `fragment()` malzemenin sayı bloğu yerine tuval matrisini okuyor.
  Önceki tahmin (`vec3`+`float` dizilişi) yanlıştı; dörtlü gruplar kırmızıyı efektleri kapatarak gizlemişti (gece de gündüz
  gibiydi). Sayılar artık genel ayar, `vertex()`'te okunuyor. Emülatörde görüldü: bulut, sabah, gün batımı, gece, pencereler.
- **Açık:** emülatörde gece meşalelerin yere düşen ışığı masaüstündekinden zayıf ya da yok; nedeni bulunmadı.
- ? Gerçek tablette denenmedi, FPS ölçülmedi.

## Sıradaki adım

1. Masaüstünde dört vaktin resmini çek, öncekilerle aynı mı bak (`resim` kipi).
2. Birleşik x86_64 APK ile emülatörde dört vakti, yere düşen ışığı, iki parmağı, ana ekrana çıkıp dönmeyi dene.
   Yerelde KVM yok: `ANDROID_I_WANT_MY_TCG=yes emulator -accel off`, IPv6 olmadığı için `ADB_SERVER_SOCKET=localabstract:adbgd`,
   sonra `adb connect 127.0.0.1:5555`. Açılış 3 dk, uygulamanın köyü çizmesi 2-4 dk sürer.
3. arm64+armv7 APK'yı yeniden derle; APK, kurulum adımları, film ve yan yana resmi sahibine ver.
