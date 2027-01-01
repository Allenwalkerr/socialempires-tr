(while sleep 1; do echo "$(date +%T) $(timeout 5 adb get-state 2>&1) qemu=$(pgrep -fc qemu-system) adb=$(pgrep -x adb | tr '\n' ,) up=$(timeout 3 adb shell 'cut -d" " -f1 /proc/uptime; pidof adbd zygote64 io.github.lahmacunveayran.socialempirestr' 2>&1 | tr '\r\n' '  ')"; done > tani-durum.txt) &
bash android/sinama.sh sinama/*.apk oyun.png; echo "KOD $?"
sleep 6; adb logcat -d -b all > tani-logcat.txt
grep -vE " device " tani-durum.txt | head -20
