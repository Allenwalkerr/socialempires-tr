#!/usr/bin/env bash
# Emülatörde kabul kapısı: uygulama kurulur, yeni imparatorluk kurup oyuna girer (Sinama.kt), oyun gerçekten çizilir,
# dokunuşa yanıt verir ve arka plandan dönünce sürer. Ekran görüntüleri ekran/ klasörüne iner.
# Kullanım (emülatör açıkken): bash mobil/sinama.sh <hata ayıklama apk'sı> [gl|vulkan] [yayın apk'sı] [sonraki yayın apk'sı]
# Yayın apk'sı R8 ile küçültülür; oyuncuya giden odur, bu yüzden o da kurulup düğmeye basılarak oyuna girilir.
set -uo pipefail
APK="$1"; SURUCU="${2:-gl}"; YAYIN="${3:-}"; YENI="${4:-}"
PAKET=io.github.lahmacunveayran.socialempires
EKRAN="ekran-$SURUCU"; mkdir -p "$EKRAN"
EN_AZ_KENAR=12 # düz renk parçada 1-2, dokulu çimende onlarca
EN_AZ_RENK=300  # boş yeşil alanda 1, haritası çizilmiş oyunda binlerce

trap 'bash "$(dirname "$0")/../android/emulator_bekcisi.sh"' EXIT # kapanışta takılan emülatör işi düşürmesin (S-107)
adim() { echo "== $(date +%H:%M:%S) $*"; }
gunluk() { timeout 30 adb logcat -d -s SocialEmpires:V SEMotor:V python.stdout:V python.stderr:V AndroidRuntime:E libc:F DEBUG:V; }
ekranlar() {
  for ad in $(timeout 20 adb shell run-as "$PAKET" ls files/sinama 2>/dev/null | tr -d '\r'); do
    timeout 60 adb exec-out run-as "$PAKET" cat "files/sinama/$ad" > "$EKRAN/$ad"
  done
}
dus() {
  timeout 40 adb logcat -d > gunluk-tam.txt; echo "DÜŞTÜ: $*"; ekranlar
  timeout 20 adb shell dumpsys activity exit-info "$PAKET" | head -40; gunluk | grep -v "Loading save" | tail -150; exit 1; }
# bekle <süre sn> <günlükte aranan>
bekle() {
  local son=$(( $(date +%s) + $1 ))
  while [ "$(date +%s)" -lt "$son" ]; do
    gunluk > gunluk.txt 2>/dev/null
    grep -q "$2" gunluk.txt && return 0
    grep -qE "Motor hatasi|Motor coktu|FATAL EXCEPTION|Sunucu acilamadi|Fatal signal" gunluk.txt && return 1
    sleep 3
  done
  return 1
}

# İki sürücü iki ekran biçiminde: gl 20:9 telefon, vulkan 16:10 tablet
if [ "$SURUCU" = gl ]; then boy=720x1600; yogunluk=280; else boy=1280x800; yogunluk=160; fi
timeout 20 adb shell wm size "$boy" && timeout 20 adb shell wm density "$yogunluk"
adim "Kurulum"
timeout 20 adb uninstall "$PAKET" >/dev/null 2>&1
timeout 240 adb install "$APK" || exit 1
timeout 20 adb logcat -c
[ "$SURUCU" = vulkan ] && vulkan=true || vulkan=false
timeout 60 adb shell am start -W -n "$PAKET/.AnaEtkinlik" --ez sinama true --ez vulkan "$vulkan" || exit 1
surec=$(timeout 20 adb shell pidof "$PAKET" | tr -d '\r')
adim "Ana ekran"
bekle 240 "SINAMA ekran 1-ana" || dus "ana ekran açılmadı"
adim "Oyun yükleniyor"
bekle 420 "Oyun acildi" || dus "oyun açılmadı"
bekle 660 "SINAMA bitti" || dus "sınama adımları bitmedi"
[ "$(timeout 20 adb shell pidof "$PAKET" | tr -d '\r')" = "$surec" ] || dus "uygulama sınama sırasında kapanıp yeniden açıldı"
grep -q "Motor bellekte kaldi" gunluk.txt && dus "kapatılan oyun bellekte kaldı"
adim "Arka plan ve dönüş"
timeout 20 adb shell input keyevent KEYCODE_HOME; sleep 4
# Simgeye dokunmakla aynı niyet: açık oyun öne gelmeli, üstüne ikinci ana ekran açılmamalı
timeout 20 adb shell monkey -p "$PAKET" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
bekle 60 "SINAMA donus tamam" || dus "arka plandan dönünce oyun sürmedi"
[ "$(timeout 20 adb shell pidof "$PAKET" | tr -d '\r')" = "$surec" ] || dus "arka plandan dönünce uygulama baştan açıldı"
ekranlar
grep -E "Cizici|SINAMA|kademe|surucu degisti" gunluk.txt
# olcu <ekran adı> <renk|kenar>
olcu() { sed -n "s/.*SINAMA ekran $1 .*$2=\([0-9]*\).*/\1/p" gunluk.txt | tail -1; }
for ad in 3-oyun 6-gecis 7-tamekran 8-surukleme 9-donus; do
  r=$(olcu "$ad" renk); [ "${r:-0}" -ge "$EN_AZ_RENK" ] || dus "$ad: oyun çizilmedi (renk ${r:-yok})"
done
k=$(olcu 7-tamekran kenar); [ "${k:-0}" -ge "$EN_AZ_KENAR" ] || dus "tam ekranda boş kalan kenar var (en boş parçada ${k:-yok} renk)"
grep -q "SINAMA yuklenirken kapat-ac yuklendi=false" gunluk.txt || dus "yüklenirken kapatma sınanmadı"
grep -qE "SINAMA gecis yuzey=([0-9]+x[0-9]+) pencere=\1" gunluk.txt || dus "eğitim bitince oyun ekrana yayılmadı"
grep -q "SINAMA dokunus adim=[1-9]" gunluk.txt || dus "oyun dokunuşa yanıt vermedi"
if grep -q "surucu degisti" gunluk.txt; then
  adim "Tamam, ama $SURUCU bu emülatörde boş çizdi; uygulama öteki sürücüye kendisi geçti. $SURUCU çizimi SINANMADI."
else
  adim "Tamam ($SURUCU): oyun motorla açıldı ve çizildi"
fi

# Godot köyü (docs/YOL_HARITASI_GODOT.md G1): düğmeyle açılır, çizilir, geri çıkılır, ikinci kez açılır; sunucu hiç kapanmaz
if [ "$SURUCU" = vulkan ]; then
  koy_gunlugu() { timeout 30 adb logcat -d -s godot:V; }
  adim "Godot köyü"
  # Android'in soruları (bildirim izni, tam ekran açıklaması) düğmenin üstüne gelmesin
  timeout 20 adb shell pm grant "$PAKET" android.permission.POST_NOTIFICATIONS
  timeout 20 adb shell settings put secure immersive_mode_confirmations confirmed
  timeout 20 adb shell am force-stop "$PAKET"; timeout 20 adb logcat -c
  timeout 60 adb shell am start -W -n "$PAKET/.AnaEtkinlik" || exit 1
  bekle 240 "Sunucu hazir" || dus "sunucu açılmadı"
  surec=$(timeout 20 adb shell pidof "$PAKET" | tr -d '\r')
  for kez in 1 2; do
    son=$(( $(date +%s) + 300 )); satir=
    while [ "$(date +%s)" -lt "$son" ] && [ -z "$satir" ]; do
      # "Godot" düğmesi (1280x800; yeri EkranTesti.anaEkran'da denetlenir)
      [ -n "$(timeout 20 adb shell pidof "$PAKET:koy")" ] || timeout 20 adb shell input tap 105 738
      sleep 5; satir=$(koy_gunlugu | grep "KOY hazir" | tail -1)
    done
    sleep 5; timeout 40 adb exec-out screencap -p > "$EKRAN/10-godot-$kez.png"; koy_gunlugu > gunluk-godot.txt
    [ -n "$satir" ] || dus "Godot köyü açılmadı ($kez. kez)"
    echo "$satir"
    grep -q " eksik= sure" <<< "$satir" || dus "Godot köyünde eksik çizim var"
    [ "$(stat -c %s "$EKRAN/10-godot-$kez.png")" -gt 200000 ] || dus "Godot köyü çizilmedi (boş ekran)" # boş ekran 6-13 KB
    timeout 20 adb shell input keyevent KEYCODE_BACK
    for _ in $(seq 10); do # yüklü emülatörde kapanış 5 saniyeyi geçebiliyor (S-118)
      sleep 2; [ -n "$(timeout 20 adb shell pidof "$PAKET:koy")" ] || break
    done
    timeout 20 adb logcat -c
    [ "$(timeout 20 adb shell pidof "$PAKET" | tr -d '\r')" = "$surec" ] || dus "köy açıkken ya da kapanınca sunucu kapandı"
    [ -z "$(timeout 20 adb shell pidof "$PAKET:koy")" ] || dus "geri tuşu köyü kapatmadı"
  done
  adim "Tamam: köy Godot'ta iki kez açıldı, sunucu ayakta kaldı"
fi

[ -n "$YAYIN" ] || exit 0
adim "Yayın sürümü"
timeout 20 adb uninstall "$PAKET" >/dev/null
timeout 240 adb install -g "$YAYIN" || exit 1  # -g: bildirim izni sorusu düğmenin üstüne gelmesin
timeout 20 adb logcat -c
timeout 60 adb shell am start -W -n "$PAKET/.AnaEtkinlik" || exit 1
son=$(( $(date +%s) + 300 )); girdi=
while [ "$(date +%s)" -lt "$son" ]; do
  # "İmparatorluğunu Kur" (1280x800; yeri EkranTesti.ilkKoy'de denetlenir); sunucu hazır olana dek düğme yoktur
  [ -n "$girdi" ] || timeout 20 adb shell input tap 400 590
  sleep 5
  gunluk > gunluk-yayin.txt 2>/dev/null
  grep -q "Cizici" gunluk-yayin.txt && girdi=1
  grep -qE "Motor hatasi|Motor coktu|FATAL EXCEPTION|Sunucu acilamadi|Fatal signal" gunluk-yayin.txt && break
  grep -q "Oyun acildi" gunluk-yayin.txt && { sleep 15; gunluk > gunluk-yayin.txt; tamam=1; break; }
done
timeout 40 adb exec-out screencap -p > "$EKRAN/9-yayin.png"
if [ -z "${tamam:-}" ] || grep -qE "Goruntu bos|Motor hatasi|Motor coktu|FATAL EXCEPTION|Fatal signal" gunluk-yayin.txt; then
  echo "DÜŞTÜ: yayın sürümü oyunu açamadı"; tail -120 gunluk-yayin.txt; exit 1
fi
adim "Tamam: yayın sürümü oyunu açtı"

[ -n "$YENI" ] || exit 0
adim "Güncelleme: aynı anahtarlı yeni sürüm eskisinin üstüne"
timeout 20 adb shell am force-stop "$PAKET"
timeout 30 adb root >/dev/null; sleep 3; timeout 30 adb wait-for-device  # yayın sürümünün dosyaları run-as ile okunamaz
koyler() { timeout 30 adb shell "cd /data/data/$PAKET/files/socialempires/saves && sha256sum *.save.json" | tr -d '\r' | sort; }
surum() { timeout 20 adb shell dumpsys package "$PAKET" | sed -n 's/.*versionCode=\([0-9]*\).*/\1/p' | head -1; }
once=$(koyler); eski=$(surum)
[ -n "$once" ] || { echo "DÜŞTÜ: güncellemeden önce köy dosyası bulunamadı"; exit 1; }
timeout 240 adb install -r "$YENI" || { echo "DÜŞTÜ: yeni sürüm eskisinin üstüne kurulamadı"; exit 1; }
[ "$(surum)" -gt "$eski" ] || { echo "DÜŞTÜ: sürüm numarası artmadı"; exit 1; }
[ "$(koyler)" = "$once" ] || { echo "DÜŞTÜ: güncelleme köy dosyalarını değiştirdi"; koyler; exit 1; }
adim "Tamam: $(echo "$once" | wc -l) köy dosyasının SHA-256 özeti güncellemeden önce ve sonra aynı ($eski → $(surum))"
