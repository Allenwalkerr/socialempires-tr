#!/usr/bin/env bash
# Emülatörde kabul kapısı: APK kurulur, açılır; uygulamanın içindeki sunucu 4 dakika içinde hazır olmalı,
# Ruffle uygulamayla gelmiş olmalı. Sonra uygulamanın kendi WebView'u DevTools ile sürülür (sinama_oyun.js):
# yeni imparatorluk, "Krallığa Gir", oyun yüklenmeli ve oyun sunucuya "init" bitişini bildirmeli.
# Uygulama sunucuyu açamazsa beklemeden düşer.
# Her adımın süre sınırı vardır; takılan adım günlükte adıyla görünür.
# Oyun gerçekten çizilmiş olmalı: boş alan düşürür (DNT-88).
# Kabuktan ekran görüntüsü (adb screencap) alınmaz: emülatörün grafik katmanını iki kez düşürdü.
# Kullanım (emülatör açıkken, playwright-core kurulu): bash android/sinama.sh <apk> [oyun.png]
set -uo pipefail
APK="$1"
OYUN_EKRANI="${2:-oyun.png}"
PAKET=io.github.lahmacunveayran.socialempirestr

adim() { echo "== $(date +%H:%M:%S) $*"; }
gunluk() {
  echo "--- Python ve uygulama günlüğü ---"
  timeout 30 adb logcat -d -s python.stdout:V python.stderr:V SocialEmpires:V AndroidRuntime:E | tail -80
}

# Düşünce emülatörün kendisi ölmüşse işaret bırakılır: iş akışı yalnızca o zaman bir kez baştan dener (S-106)
rm -f emulator-kapandi
trap 'kod=$?; [ "$kod" = 0 ] || emulator_oldu_mu; exit "$kod"' EXIT
emulator_oldu_mu() {
  for _ in 1 2 3 4 5; do
    [ "$(timeout 10 adb get-state 2>/dev/null)" = device ] && return
    sleep 3
  done
  echo "Emülatör kapanmış: uygulamanın değil emülatörün hatası"; touch emulator-kapandi
}

# Tablet boyutu: emülatörün varsayılan 640×320 ekranı oyunun 760×600 sahnesinden küçük, gerçek kullanımı göstermiyor
timeout 20 adb shell wm size 1280x800 && timeout 20 adb shell wm density 160
adim "APK kuruluyor"
timeout 180 adb install -r "$APK" || exit 1
timeout 20 adb logcat -c
baslangic=$(date +%s)
adim "Uygulama açılıyor"
timeout 60 adb shell am start -n "$PAKET/.MainActivity" --ez sinama true || exit 1
timeout 20 adb forward tcp:5050 tcp:5050 || exit 1

adim "Sunucu bekleniyor"
hazir=0
while [ $(( $(date +%s) - baslangic )) -lt 240 ]; do
  if curl -fsS --max-time 3 http://127.0.0.1:5050/saglik/hazir >/dev/null 2>&1; then hazir=1; break; fi
  if timeout 20 adb logcat -d -s SocialEmpires:E | grep -q "Sunucu acilamadi"; then
    adim "Uygulama sunucuyu açamadı"; gunluk; exit 1
  fi
  sleep 2
done
echo "Hazır olma süresi: $(( $(date +%s) - baslangic )) sn"

gunluk

[ "$hazir" = 1 ] || { echo "Sunucu 4 dakika içinde hazır olmadı"; exit 1; }
adim "Sağlık"
curl -fsS --max-time 10 http://127.0.0.1:5050/saglik || exit 1
echo
RUFFLE=$(sed -n 's/^SURUM = "\(.*\)"/\1/p' "$(dirname "$0")/../oyun/ruffle.py")
kod=$(curl -s --max-time 60 -o /dev/null -w "%{http_code}" "http://127.0.0.1:5050/ruffle/$RUFFLE/ruffle.js")
[ "$kod" = 200 ] || { echo "Ruffle uygulamayla gelmemiş ($kod)"; exit 1; }
pid=$(timeout 20 adb shell pidof "$PAKET" | tr -d '\r') || true
[ -n "$pid" ] || { echo "Uygulama kapanmış"; exit 1; }

[ "${KOL:-}" = telefon-olur ] && adb emu kill && sleep 5
[ "${KOL:-}" = uygulama-olur ] && (sleep 25; adb shell am force-stop "$PAKET") &
adim "WebView'a DevTools ile bağlanılıyor (pid $pid)"
# Node'un kendi beklemeleri 600 sn'yi aşabiliyor; öldürülürse tanı çıktısı kaybolur
timeout 1200 node "$(dirname "$0")/sinama_oyun.js" "$PAKET" "$OYUN_EKRANI"
[ $? = 0 ] || {
  echo "Oyun WebView'da yüklenmedi"
  if [ "$(timeout 10 adb get-state 2>/dev/null)" != device ]; then
    echo "Emülatör kapandı (grafik katmanı çökmüş olabilir); cihaz günlüğü alınamıyor"; exit 1
  fi
  echo "--- Uygulama yaşam döngüsü ve öndeki pencere ---"
  timeout 30 adb logcat -d -s SocialEmpires:V | tail -40
  timeout 20 adb shell dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -5
  timeout 20 adb shell dumpsys activity activities | grep -E "ResumedActivity|topResumed" | head -5
  echo "--- WebView, çökme ve sistem günlüğü ---"
  timeout 30 adb logcat -d -s SocialEmpires:V chromium:V cr_AwContents:V DEBUG:V libc:F ActivityManager:I lowmemorykiller:V \
    | grep -v "Loading save" | tail -120
  exit 1
}
adim "Tamam: sunucu hazır, oyun Android WebView'da açıldı ve çizildi."
