#!/usr/bin/env bash
# CI'da sınama bitince çağrılır: kapanması istenen emülatör takılırsa süreçleri bir dakika sonra öldürülür. Takılınca iş,
# sonucu belli olduğu hâlde süre sınırına (35-45 dk) kadar bekleyip iptal oluyordu (S-107, çalışma 53117248859).
# Yalnızca o an açık olan emülatörün süreçleri hedeflenir; ikinci denemenin emülatörüne dokunmaz.
[ "${GITHUB_ACTIONS:-}" = true ] || exit 0
surecler=$(pgrep -f 'qemu-system|crashpad_handler|netsimd')
[ -n "$surecler" ] || exit 0
# Ayrı oturum ve kapalı çıktı: çağıran adım bu beklemeyi beklemez
setsid nohup bash -c 'sleep "$0"; kill -9 "$@" 2>/dev/null' "${EMULATOR_BEKLE:-60}" $surecler </dev/null >/dev/null 2>&1 &
exit 0
