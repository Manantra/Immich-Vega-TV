#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
mkdir -p "$scratch/bin"
cat > "$scratch/bin/vega" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
if [[ "$1 $2" == "project generate" ]]; then
  while [[ $# -gt 0 ]]; do
    if [[ "$1" == "--outputDir" ]]; then target="$2"; shift; fi
    shift
  done
  mkdir -p "$target/src"
  echo '{}' > "$target/package.json"
  printf '%s\n' "module.exports = {presets: ['module:metro-react-native-babel-preset'], plugins: ['existing-plugin']};" > "$target/babel.config.js"
  touch "$target/manifest.toml"
  if [[ "$LAYOUT" == "root" ]]; then
    echo 'export default function App() {}' > "$target/App.tsx"
  else
    echo 'export const App = () => null;' > "$target/src/App.tsx"
    printf '%s\n' "import { App } from './src/App';" > "$target/index.js"
  fi
elif [[ "$*" == "project update-manifest --os-min 2.0 --os-version 2.0" ]]; then
  printf '[os.version]\nmin = "2.0"\ntarget = "2.0"\n' > manifest.toml
else
  exit 1
fi
STUB
chmod +x "$scratch/bin/vega"
export PATH="$scratch/bin:$PATH"
for LAYOUT in root src; do
  export LAYOUT
  project="$scratch/$LAYOUT"
  mkdir -p "$project/scripts"
  cp "$repo/scripts/prepare-vega.sh" "$repo/scripts/configure-media.cjs" "$repo/scripts/generate-demo-video.sh" "$project/scripts/"
  cp -R "$repo/src" "$project/"
  bash "$project/scripts/prepare-vega.sh"
  target="$project/.vega-local/ImmichVegaTV"
  test -f "$target/immich-app/ImmichApp.tsx"
  test -f "$target/immich-app/immich/demo.ts"
  test -f "$target/App.original.txt"
  test -s "$target/assets/immich-demo.mp4"
  node -e 'const p=require(process.argv[1]);if(p.dependencies["@amazon-devices/react-native-w3cmedia"]!=="~2.3.2")process.exit(1)' "$target/package.json"
  grep -F 'id = "com.amazon.media.server"' "$target/manifest.toml"
  cp "$target/manifest.toml" "$target/manifest.before"
  (cd "$target" && node "$project/scripts/configure-media.cjs")
  cmp "$target/manifest.before" "$target/manifest.toml"
  node -e 'const assert=require("node:assert/strict");const b=require(process.argv[1]);assert.equal(b.presets[0][1].useTransformReactJSXExperimental,true);assert.deepEqual(b.plugins,["existing-plugin",["@babel/plugin-transform-react-jsx",{runtime:"automatic"}]])' "$target/babel.config.js"
  python3 -c 'import sys,tomllib; m=tomllib.load(open(sys.argv[1],"rb")); assert m["os"]["version"]["min"]=="2.0"; assert len(m["wants"]["service"])==8; assert m["offers"]["service"][0]["id"]=="com.amazon.gipc.uuid.*"' "$target/manifest.toml"
  ffprobe -v error -select_streams v:0 -show_entries stream=codec_name -of default=nw=1:nk=1 "$target/assets/immich-demo.mp4" | grep -Fx h264
  node -e 'const p=require(process.argv[1]);const k="@react-native-async-storage/async-storage";if(p.dependencies[k]!=="npm:@amazon-devices/react-native-async-storage__async-storage@~2.1.0"||p.overrides[k]!==p.dependencies[k]) process.exit(1)' "$target/package.json"
  if [[ "$LAYOUT" == "root" ]]; then
    grep -Fx "export {default, default as App} from './immich-app/ImmichApp';" "$target/App.tsx"
  else
    grep -Fx "export {default, default as App} from '../immich-app/ImmichApp';" "$target/src/App.tsx"
    grep -Fx "import { App } from './src/App';" "$target/index.js"
  fi
  if bash "$project/scripts/prepare-vega.sh"; then
    echo "Expected existing-project protection to fail." >&2; exit 1
  fi
done
echo "Bootstrap stub checks passed (not a native SDK build)."

# Assert that generated-only diagnostic variants isolate native dependencies.
for variant in photo-memory photo-storage media-memory; do
  project="$scratch/$variant"
  mkdir -p "$project/scripts"
  cp "$repo/scripts/"{prepare-vega.sh,configure-media.cjs,configure-diagnostic-variant.cjs,generate-demo-video.sh} "$project/scripts/"
  cp -R "$repo/src" "$project/"
  IMMICH_DIAGNOSTIC_VARIANT="$variant" bash "$project/scripts/prepare-vega.sh"
  target="$project/.vega-local/ImmichVegaTV"
  node -e 'const a=require("node:assert/strict");const p=require(process.argv[1]);const v=process.argv[2];a.equal(!!p.dependencies?.["@react-native-async-storage/async-storage"],v==="photo-storage");a.equal(!!p.dependencies?.["@amazon-devices/react-native-w3cmedia"],v==="media-memory");' "$target/package.json" "$variant"
  grep -F "DIAGNOSTIC $variant" "$target/immich-app/ImmichApp.tsx"
  if [[ "$variant" == photo-* ]]; then
    ! grep -Fq '@amazon-devices/react-native-w3cmedia' "$target/immich-app/ui/VideoScreen.tsx"
    ! grep -Fq 'com.amazon.media.server' "$target/manifest.toml"
  else
    test -s "$target/assets/immich-demo.mp4"
  fi
  if [[ "$variant" == *-memory ]]; then
    test -f "$target/immich-app/ui/DiagnosticMemoryStorage.ts"
    ! grep -Fq '@react-native-async-storage/async-storage' "$target/immich-app/ImmichApp.tsx"
  fi
  cmp "$repo/src/ImmichApp.tsx" "$project/src/ImmichApp.tsx"
done
echo "Diagnostic isolation checks passed (simulated SDK)."

for variant in entry-probe core-probe; do
  project="$scratch/$variant"
  mkdir -p "$project/scripts"
  cp "$repo/scripts/"{prepare-vega.sh,configure-media.cjs,configure-diagnostic-variant.cjs,generate-demo-video.sh} "$project/scripts/"
  cp -R "$repo/src" "$project/"
  IMMICH_DIAGNOSTIC_VARIANT="$variant" bash "$project/scripts/prepare-vega.sh"
  target="$project/.vega-local/ImmichVegaTV"
  grep -F "DIAGNOSTIC $variant" "$target/immich-app/ImmichApp.tsx"
  if [[ "$variant" == core-probe ]]; then
    grep -F 'client.version()' "$target/immich-app/ImmichApp.tsx"
  else
    ! grep -Fq 'immich/client' "$target/immich-app/ImmichApp.tsx"
  fi
  cmp "$repo/src/ImmichApp.tsx" "$project/src/ImmichApp.tsx"
done
