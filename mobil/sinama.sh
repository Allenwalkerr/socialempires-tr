#!/usr/bin/env bash
# Emülatörde kabul kapısı: uygulama kurulur, yeni imparatorluk kurup oyuna girer (Sinama.kt), oyun gerçekten çizilir,
# dokunuşa yanıt verir ve arka plandan dönünce sürer. Ekran görüntüleri ekran/ klasörüne iner.
# Kullanım (emülatör açıkken): bash mobil/sinama.sh <hata ayıklama apk'sı> [gl|vulkan]
set -uo pipefail
APK="$1"; SURUCU="${2:-gl}"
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
dus() { timeout 40 adb logcat -d > gunluk-tam.txt; echo "DÜŞTÜ: $*"; ekranlar; gunluk | grep -v "Loading save" | tail -150; exit 1; }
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
adim "Ana ekran"
bekle 240 "SINAMA ekran 1-ana" || dus "ana ekran açılmadı"
adim "Oyun yükleniyor"
bekle 420 "Oyun acildi" || dus "oyun açılmadı"
bekle 480 "SINAMA bitti" || dus "sınama adımları bitmedi"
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
