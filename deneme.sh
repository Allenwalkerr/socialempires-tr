adb root; sleep 4; adb wait-for-device
[ -z "$HWUI" ] || adb shell setprop debug.hwui.renderer "$HWUI"
[ -z "$BAYRAK" ] || { adb shell "echo '_ $BAYRAK' > /data/local/tmp/webview-command-line; chmod 644 /data/local/tmp/webview-command-line; cat /data/local/tmp/webview-command-line"; }
sed -i 's/^const DENEMELER = .*/const DENEMELER = [["", "high"], ["webgl", "low"]];/' android/sinama_oyun.js
timeout 600 bash android/sinama.sh sinama/*.apk oyun.png
