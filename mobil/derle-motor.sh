#!/usr/bin/env bash
# Oyun motorunu Android için derler: bash mobil/derle-motor.sh [abi ...]  (varsayılan: üç mimari)
# Gerekenler: rustup (sürüm motor/rust-toolchain.toml'da) ve ANDROID_NDK_ROOT.
set -euo pipefail
cd "$(dirname "$0")/motor"
: "${ANDROID_NDK_ROOT:?NDK klasörünü ANDROID_NDK_ROOT ile verin}"
araclar="$(ls -d "$ANDROID_NDK_ROOT"/toolchains/llvm/prebuilt/*/bin | head -1)"
[ $# -gt 0 ] || set -- arm64-v8a armeabi-v7a x86_64
for abi in "$@"; do
  case "$abi" in
    arm64-v8a) hedef=aarch64-linux-android; onek=aarch64-linux-android ;;
    armeabi-v7a) hedef=armv7-linux-androideabi; onek=armv7a-linux-androideabi ;;
    x86_64) hedef=x86_64-linux-android; onek=x86_64-linux-android ;;
    *) echo "Bilinmeyen mimari: $abi"; exit 1 ;;
  esac
  clang="$araclar/${onek}26-clang"
  ad="$(echo "$hedef" | tr 'a-z-' 'A-Z_')"
  # 16 KB sayfa: yeni Android cihazları 4 KB hizalı kitaplığı yüklemez
  env "CARGO_TARGET_${ad}_LINKER=$clang" "CARGO_TARGET_${ad}_RUSTFLAGS=-Clink-arg=-Wl,-z,max-page-size=16384" \
    "CC_${hedef//-/_}=$clang" "CXX_${hedef//-/_}=$clang++" "AR_${hedef//-/_}=$araclar/llvm-ar" \
    cargo build --release --locked --target "$hedef"
  mkdir -p "../app/build/motor/$abi"
  cp "target/$hedef/release/libse_motor.so" "../app/build/motor/$abi/"
  ls -l "../app/build/motor/$abi/libse_motor.so"
done
