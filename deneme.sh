P=io.github.lahmacunveayran.socialempirestr
adb shell wm size 1280x800; adb shell wm density 160
timeout 180 adb install -r sinama/*.apk; adb shell am start -n $P/.MainActivity --ez sinama true; adb forward tcp:5050 tcp:5050
for i in $(seq 120); do curl -fs -m3 127.0.0.1:5050/saglik/hazir >/dev/null && break; sleep 2; done
timeout 700 node tani_android.js $P
