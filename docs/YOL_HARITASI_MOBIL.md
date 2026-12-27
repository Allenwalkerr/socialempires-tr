# Yeni Android uygulaması (`mobil/`): yol haritası

Karar: KAR-39. Oyun tarayıcı (WebView) olmadan, Ruffle çekirdeğinin Rust ile derlenmiş haliyle (`mobil/motor`) doğrudan
Android yüzeyine çizilir. Ekranlar Kotlin/Compose ve oyunun kendi görselleridir. Sunucu aynı Python sunucusudur (Chaquopy,
kapı 5052). Kimliği `io.github.lahmacunveayran.socialempires`: eski uygulamayla (`android/`) yan yana kurulur.

| Adım | Durum |
| --- | --- |
| Motor üç mimaride derlenir (arm64, armv7, x86_64) | ✔ CI 52028193608 |
| Ana ekran, yükleme, menü, Şeref Kürsüsü, Ayarlar | ✔ emülatörde görüldü |
| Oyun Vulkan ile çizilir | ✔ emülatörde görüldü (6226 renk) |
| Oyun OpenGL ile çizilir | ✘ emülatörde simsiyah (DNT-89); bilgisayarda çiziyor |
| Tam ekranda karartma ekranın tamamını örter | ✘ yalnızca sağ alt çeyrek (DNT-90) |
| Ses | ? emülatörde ses yok (`-noaudio`), motor sessiz sürüyor; telefonda denenmeli |
| Dokunma, iki parmakla yakınlaşma, klavye | ? yazıldı, denenmedi |
| İnternetsiz paket ve Wi-Fi ile taşıma ekranları | yapılmadı |
| Gerçek tablette ve telefonda deneme | yapılmadı |

Yerelde: `ANDROID_HOME` ve `ANDROID_NDK_ROOT` ayarlanır, `bash mobil/derle-motor.sh <abi>`,
`python araclar/mobil_paketi.py`, `gradle -p mobil :app:testDebugUnitTest :app:assembleDebug`.
Emülatör sınaması: `bash mobil/sinama.sh <apk> [gl|vulkan]`; CI'da `mobil.yml` (dala her itişte çalışır), ekran görüntüleri
`mobil-ekran-*` çıktısında, APK `mobil-apk` çıktısında.
