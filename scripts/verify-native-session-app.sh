#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Verify actual clean main-app packages with the official Vega Packaging Tool.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target="$(cd "${1:?Usage: verify-native-session-app.sh PROJECT_DIR}" && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
for arch in aarch64 armv7 x86_64; do
  pkg="$target/build/$arch-release/immichvegatv_$arch.vpkg"
  [[ -s "$pkg" ]] || { echo "Missing $arch package" >&2; exit 1; }
  if ! vega exec vpt validate "$pkg" > "$scratch/validation" 2>&1; then
    cat "$scratch/validation"
    exit 1
  fi
  cat "$scratch/validation"
  if [[ "${IMMICH_REQUIRE_NO_DSO:-0}" == 1 ]] && grep -Ei 'dlopen usage' "$scratch/validation"; then
    echo "$arch: unexpected SDK dlopen warning" >&2
    exit 1
  fi
  vega exec vpt show-contents "$pkg" > "$scratch/contents"
  grep -Fx "lib/$arch/libImmichTransport.so" "$scratch/contents"
  grep -Fx 'assets/immich-public-ca.pem' "$scratch/contents"
  grep -Fx 'assets/immich-demo.mp4' "$scratch/contents"
  if grep -Ei 'ImmichTransportProbe|transport-probe|\.(key|p12|pfx)$' "$scratch/contents"; then
    echo "Unexpected diagnostic library or credential asset" >&2
    exit 1
  fi
  # Only the reviewed public CA file may have a certificate extension.
  if grep -Ei '\.(pem|crt|cer)$' "$scratch/contents" | grep -Fvx 'assets/immich-public-ca.pem'; then
    echo "Unexpected certificate asset" >&2
    exit 1
  fi
  ca="$scratch/$arch.pem"
  vega exec vpt dump "$pkg" assets/immich-public-ca.pem --dest-path "$ca"
  python3 "$root/scripts/stage-public-ca.py" "$ca"
  echo "Verified $arch native session package"
done
