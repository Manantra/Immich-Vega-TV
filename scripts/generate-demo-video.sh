#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Generates a synthetic color-pattern video, with no external media or network.
set -euo pipefail
out="${1:?Usage: bash scripts/generate-demo-video.sh OUTPUT.mp4}"
command -v ffmpeg >/dev/null || { echo "Install ffmpeg with libx264 support." >&2; exit 1; }
if [[ -e "$out" ]]; then echo "Refusing to overwrite $out" >&2; exit 1; fi
mkdir -p "$(dirname "$out")"
ffmpeg -nostdin -hide_banner -loglevel error -n -f lavfi -i 'testsrc2=size=320x180:rate=24' \
  -t 20 -an -c:v libx264 -preset fast -crf 26 -pix_fmt yuv420p -movflags +faststart "$out"
