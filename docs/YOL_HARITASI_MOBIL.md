# Yeni Android uygulaması (`mobil/`): yol haritası

Karar: KAR-39. Oyun tarayıcı (WebView) olmadan, Ruffle çekirdeğinin Rust ile derlenmiş haliyle (`mobil/motor`) doğrudan
Android yüzeyine çizilir. Ekranlar Kotlin/Compose ve oyunun kendi görselleridir. Sunucu aynı Python sunucusudur (Chaquopy,
kapı 5052). Kimliği `io.github.lahmacunveayran.socialempires`: eski uygulamayla (`android/`) yan yana kurulur.

| Adım | Durum |
| --- | --- |
| Motor üç mimaride derlenir (arm64, armv7, x86_64) | ✔ CI 52028193608 |
| Ana ekran, yükleme, menü, Şeref Kürsüsü, Ayarlar | ✔ emülatörde görüldü |
| Oyun Vulkan ile çizilir | ✔ emülatörde görüldü (6226 renk) |
| Oyun OpenGL ile çizilir | ◐ bilgisayarda çiziyor; emülatörde emülatörün kendi hatasıyla siyah (DNT-89), uygulama Vulkan'a kendisi geçiyor |
| Eğitim 760×600 oranında, bitince tam ekran (DNT-90, DNT-95) | ✔ bilgisayarda baştan sona oynandı (`mobil/masaustu/egitim.sh`) |
| Dokunma ve haritayı sürükleme | ✔ emülatörde (CI 52988160540) |
| İnternetsiz oyun ve Wi-Fi ile taşıma ekranları | ◐ açılıyor; indirme ve iki cihaz arası taşıma uygulamada denenmedi |
| Ses, iki parmakla yakınlaşma, klavye | ? yazıldı, denenmedi |
| Gerçek tablette ve telefonda deneme | yapılmadı |

Yerelde: `ANDROID_HOME` ve `ANDROID_NDK_ROOT` ayarlanır, `bash mobil/derle-motor.sh <abi>`,
`python araclar/mobil_paketi.py`, `gradle -p mobil :app:testDebugUnitTest :app:assembleDebug`.
Emülatör sınaması: `bash mobil/sinama.sh <apk> [gl|vulkan]`; CI'da `mobil.yml` (dala her itişte çalışır), ekran görüntüleri
`mobil-ekran-*` çıktısında, APK `mobil-apk` çıktısında.
