#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target="$root/.vega-local/ImmichVegaTV"
variant="${IMMICH_DIAGNOSTIC_VARIANT:-full}"
case "$variant" in full|photo-memory|photo-storage|media-memory|entry-probe|core-probe) ;; *) echo "Invalid build variant" >&2; exit 1;; esac
command -v vega >/dev/null || { echo "Install Vega SDK 2.0 first." >&2; exit 1; }
command -v node >/dev/null || { echo "Install Node.js first." >&2; exit 1; }
command -v ffmpeg >/dev/null || { echo "Install FFmpeg with libx264 support first." >&2; exit 1; }
if [[ -e "$target" ]]; then
  echo "Refusing to overwrite $target. Move it aside or remove it manually after backing up changes." >&2
  exit 1
fi
mkdir -p "$(dirname "$target")"
vega project generate --template helloWorld --name ImmichVegaTV --packageId com.manantra.immichvegatv --outputDir "$target"
if [[ ! -f "$target/manifest.toml" || ! -f "$target/package.json" ]]; then
  echo "Unexpected Vega template structure; inspect generated files." >&2; exit 1
fi
if [[ -f "$target/src/App.tsx" && ! -f "$target/App.tsx" ]]; then
  entry="$target/src/App.tsx"
elif [[ -f "$target/App.tsx" && ! -f "$target/src/App.tsx" ]]; then
  entry="$target/App.tsx"
else
  echo "Cannot unambiguously locate App.tsx; inspect the template." >&2; exit 1
fi
if [[ -e "$target/immich-app" ]]; then
  echo "Unexpected destination collision." >&2; exit 1
fi
cp -R "$root/src" "$target/immich-app"
cp "$entry" "$target/App.original.txt"
# The Amazon entry point may import App by name rather than as the default.
# Retain index.js registration and expose the same component through both exports.
if [[ -f "$target/index.js" ]]; then
  echo "Generated template App import / registration:"
  grep -E "import .*App.* from|registerComponent" "$target/index.js" || true
fi
if [[ "$entry" == "$target/src/App.tsx" ]]; then
  printf '%s\n' "export {default, default as App} from '../immich-app/ImmichApp';" > "$entry"
else
  printf '%s\n' "export {default, default as App} from './immich-app/ImmichApp';" > "$entry"
fi
cd "$target"
# Official Vega RN 0.83-compatible AsyncStorage package alias.
if [[ "$variant" == full || "$variant" == photo-storage ]]; then
node <<'NODE'
const fs = require('node:fs');
const p = JSON.parse(fs.readFileSync('package.json', 'utf8'));
const key = '@react-native-async-storage/async-storage';
const version = 'npm:@amazon-devices/react-native-async-storage__async-storage@~2.1.0';
for (const field of ['dependencies', 'overrides']) {
  p[field] ??= {};
  if (p[field][key] && p[field][key] !== version) throw Error('Conflicting AsyncStorage dependency');
  p[field][key] = version;
}
fs.writeFileSync('package.json', JSON.stringify(p, null, 2) + '\n');
NODE
fi
vega project update-manifest --os-min 2.0 --os-version 2.0
if [[ "$variant" == full || "$variant" == media-memory ]]; then
  node "$root/scripts/configure-media.cjs"
  bash "$root/scripts/generate-demo-video.sh" "$target/assets/immich-demo.mp4"
fi
if [[ "$variant" != full ]]; then
  node "$root/scripts/configure-diagnostic-variant.cjs" "$variant"
fi
echo "Prepared $target. Inspect the generated manifest and Babel media configuration (see docs/VEGA_SETUP.md), then run npm install and npm run build:app in that directory."
