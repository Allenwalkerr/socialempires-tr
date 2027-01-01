# Kalite ölçüsü

Sahibi 1 Ocak 2027: "kalite standardın olsun, teknik terimle konuşmak zorunda kalmayayım." Bir iş ancak aşağıdakilerin
hepsi tutuyorsa "bitti" diye söylenir. Tutmayan varsa hangisi olduğu açıkça yazılır.

| # | Oyuncunun gözünden | Nasıl denetlenir |
| --- | --- | --- |
| 1 | Hiçbir ekranda yazı, düğme ya da pencere taşmaz, kesilmez, üst üste binmez; dar telefon, telefon ve tablette | `EkranTesti` (CI `mobil-ekranlar`) ve resimlere gözle bakmak |
| 2 | Oyun ekranı doldurur; menüler kenarda, harita her yerde çizili | `mobil/sinama.sh` (`kenar` ölçüsü), iki ekran biçiminde |
| 3 | Yeni oyuncu eğitimi baştan sona oynar, bittiğinde oyun bozulmadan tam ekrana geçer | `mobil/masaustu/egitim.sh` ve `mobil/sinama.sh` (`6-gecis`) |
| 4 | Uygulama ne zaman kapatılırsa kapatılsın çökmez, bellekte kalmaz; geri gelince kaldığı yerden sürer | `mobil/sinama.sh` (beş kapat-aç, biri yüklenirken; arka plan) |
| 5 | Köy kaybolmaz: silen ya da üstüne yazan her iş önce sorar, yedek yazıldıktan sonra okunup denetlenir | `EkranTesti`, kod okuması |
| 6 | Görüntü canlı ve oyunun kendisi gibi; her çizim oyunun dosyasından | `tests/test_uygulama.py` `Paket`, `araclar/mobil_gorselleri.py` |
| 7 | Akıcı: cihaz yetmiyorsa kalite kendisi iner, rahatlayınca geri çıkar | `GoruntuTesti`; gerçek cihazda gözle |
| 8 | Yazılar sade, doğru Türkçe; hata olduğunda ne yapılacağı söylenir | Ekran resimlerini okumak |
| 9 | Denenmeyen şey "çalışıyor" diye söylenmez | `BULGULAR.json` işaretleri: ✔ çalıştırıldı, ◐ dolaylı, ? denenmedi |

Kurallar:

- Ölçü, hatanın gerçekten çıktığı yolu izler. İlk sürümde eğitim ortasında kapatılıp yeniden açılarak sınandığı için,
  eğitim biterken bozulan ekranı hiçbir denetim görmedi (DNT-95).
- Resim üreten her denetimin resmine gözle bakılır; "düştü/geçti" tek başına yetmez.
- Emülatör gerçek cihaz değildir; hız, ses ve dokunma hissi yalnızca sahibinin cihazında doğrulanmış sayılır.
