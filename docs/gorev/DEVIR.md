# Devir notu: bugünkü durum

Güncelleme: 1 Ocak 2027. Durum ve sıradaki adım **yalnızca burada** tutulur; her PR bu dosyayı günceller, eskisinin üstüne
yazar. Yapılanların günlüğü `docs/devlog/`'da, maddelerin kanıtı `BULGULAR.json`'dadır.

## Durum

- Sıra: `docs/MUHENDISLIK_STANDARDI.md` §6 (KAR-40). Her madde ayrı PR; kabul ölçütü ölçülmeden "bitti" denmez.
- Açık PR'lar üst üste kurulu, bu sırayla birleşir. **Birleştirmeden önce sahibine sorulur.**

| PR | Konu | Eksik kalan |
|---|---|---|
| #100 | Mobil: eğitim sonrası ekran, denetim bulguları, yeni görünüm | Sınamalar yeşil; sahibinin telefonunda deneme |
| #101 | B1: kalıcı imza, güncelleme sınaması | Sahibi anahtarı ekleyecek; iki koşunun sertifika özeti aynı çıkmalı |
| #102 | B2: kayıt yazımı | Klasör `fsync`'inin süresi tablette ölçülmedi |
| #103 | B5: bu belgelerin sadeleşmesi | - |

- Son yayımlanan APK'lar geçici anahtarla imzalı: yenisini kurmak için eskisi kaldırılır, önce köy yedeklenir.
- OpenGL çizimi emülatörde doğrulanamıyor; emülatör boş çiziyor (DNT-89).

## Sıradaki adım

1. CI sonuçlarına bakmak, düşeni düzeltmek; APK'yı sahibine göndermek.
2. **B4 denemesi:** harita menüden ayrılıyor mu, tablette kare süresi 4 ms'den az mı artıyor? Yöntem ve bilgisayardaki sonuç
   standardın 8. bölümünde. Tablet ölçümü sahibinin cihazını gerektirir.
3. Görsel efektler (KAR-41), yalnızca B4 geçerse; dört aşama, her birinde sahibinin "tamam"ı beklenir.
4. **B3:** modül döngüleri, teker teker, `import-linter` ile.

Sahibinin kararını bekleyenler: DNT-81…83, 86, 87; eski `android/` uygulamasının kaldırılması.

## Bir sonraki oturum bilsin

- Bilinen kırmızı denetim yok: düşen iş gerçek hatadır, nedeni aranır. `inceleme` yeşil görünse de sır eklenene dek inceleme
  YAPILMIYOR. adb bağlantısının neden koptuğu bilinmiyor (S-108); sınama o durumda bir kez yinelenir.
- Godot denemesi (sahibinin isteği, 1.1.2027) `claude/godot-deneme` dalında, ana oyundan ayrıdır; notu oradaki `DEVIR.md`.
- İlk iş `git config user.name` denetimi (S-65). Commit, testin sonucuna bağlanır (S-69).
- Oyunu telefon olmadan oynatmak: `mobil/masaustu`, `egitim.sh`.
