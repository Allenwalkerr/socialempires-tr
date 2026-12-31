#!/usr/bin/env bash
# Emülatörde kabul kapısı: uygulama kurulur, yeni imparatorluk kurup oyuna girer (Sinama.kt), oyun gerçekten çizilir,
# dokunuşa yanıt verir ve arka plandan dönünce sürer. Ekran görüntüleri ekran/ klasörüne iner.
# Kullanım (emülatör açıkken): bash mobil/sinama.sh <hata ayıklama apk'sı> [gl|vulkan] [yayın apk'sı]
# Yayın apk'sı R8 ile küçültülür; oyuncuya giden odur, bu yüzden o da kurulup düğmeye basılarak oyuna girilir.
set -uo pipefail
APK="$1"; SURUCU="${2:-gl}"; YAYIN="${3:-}"
PAKET=io.github.lahmacunveayran.socialempires
EKRAN="ekran-$SURUCU"; mkdir -p "$EKRAN"
EN_AZ_RENK=300  # boş yeşil alanda 1, haritası çizilmiş oyunda binlerce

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

timeout 20 adb shell wm size 1280x800 && timeout 20 adb shell wm density 160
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
timeout 20 adb shell am start -W -n "$PAKET/.AnaEtkinlik" >/dev/null
timeout 20 adb logcat -c
sleep 8
gunluk | grep -qE "Motor hatasi|Motor coktu|FATAL EXCEPTION|Fatal signal" && dus "arka plandan dönünce çöktü"
[ -n "$(timeout 20 adb shell pidof "$PAKET")" ] || dus "uygulama kapanmış"
ekranlar
grep -E "Cizici|SINAMA|kademe|surucu degisti" gunluk.txt
renk=$(sed -n 's/.*SINAMA ekran 3-oyun .*renk=\([0-9]*\).*/\1/p' gunluk.txt | tail -1)
[ "${renk:-0}" -ge "$EN_AZ_RENK" ] || dus "oyun çizilmedi (renk ${renk:-yok})"
tam=$(sed -n 's/.*SINAMA ekran 7-tamekran .*renk=\([0-9]*\).*/\1/p' gunluk.txt | tail -1)
[ "${tam:-0}" -ge "$EN_AZ_RENK" ] || dus "yeniden girişte oyun çizilmedi (renk ${tam:-yok})"
grep -q "SINAMA dokunus adim=[1-9]" gunluk.txt || dus "oyun dokunuşa yanıt vermedi"
adim "Tamam ($SURUCU): oyun motorla açıldı ve çizildi"

[ -n "$YAYIN" ] || exit 0
adim "Yayın sürümü"
timeout 20 adb uninstall "$PAKET" >/dev/null
timeout 240 adb install -g "$YAYIN" || exit 1  # -g: bildirim izni sorusu düğmenin üstüne gelmesin
timeout 20 adb logcat -c
timeout 60 adb shell am start -W -n "$PAKET/.AnaEtkinlik" || exit 1
son=$(( $(date +%s) + 300 )); girdi=
while [ "$(date +%s)" -lt "$son" ]; do
  # "Yeni İmparatorluk" (1280x800); sunucu hazır olana dek düğme basılmaz
  [ -n "$girdi" ] || timeout 20 adb shell input tap 277 401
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
