#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Inspect actual release packages with the official VPT tool.
set -euo pipefail
project="$(realpath "${1:?Usage: bash scripts/verify-packages.sh PROJECT_DIR}")"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fixture="$project/assets/immich-demo.mp4"
[[ -s "$fixture" ]] || { echo "Missing source video fixture" >&2; exit 1; }
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
failed=0
for arch in aarch64 armv7 x86_64; do
  pkg="$project/build/$arch-release/immichvegatv_$arch.vpkg"
  [[ -s "$pkg" ]] || { echo "Missing $arch package" >&2; exit 1; }
  dest="$scratch/$arch"
  mkdir -p "$dest"
  # The official strict ABI check must remain enabled for all release packages.
  vega exec vpt validate "$pkg"
  vega exec vpt info "$pkg"
  vega exec vpt show-contents "$pkg"
  vega exec vpt unpack "$pkg" --dest-path "$dest"
  # VPT may unpack into a nested package directory. Require exactly one manifest.
  mapfile -d '' -t manifests < <(find "$dest" -type f -name manifest.toml -print0)
  if [[ "${#manifests[@]}" != 1 ]]; then
    echo "Expected exactly one unpacked manifest for $arch; found ${#manifests[@]}" >&2
    find "$dest" -maxdepth 4 -type f -print
    exit 1
  fi
  package_root="$(dirname "${manifests[0]}")"
  python3 "$root/scripts/main-component.py" "${manifests[0]}"
  python3 "$root/scripts/configure-package.py" --check "${manifests[0]}"
  node "$root/scripts/check-runtime.cjs" bundle "$package_root/assets/raw/keplerscript-app-config.json"
  if [[ ! -s "$package_root/assets/immich-demo.mp4" ]]; then
    echo "Missing assets/immich-demo.mp4 in $arch package" >&2
    find "$dest" -type f -name '*.mp4' -print
    failed=1
    continue
  fi
  if ! cmp "$fixture" "$package_root/assets/immich-demo.mp4"; then
    echo "Packaged video differs from source in $arch" >&2
    failed=1
    continue
  fi
  codec="$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name -of default=nw=1:nk=1 "$package_root/assets/immich-demo.mp4")"
  [[ "$codec" == h264 ]] || { echo "Unexpected video codec: $codec" >&2; exit 1; }
  sha256sum "$pkg"
  echo "Verified $arch: manifest identity, entry point, bundled MP4 and H.264 stream."
done
exit "$failed"
