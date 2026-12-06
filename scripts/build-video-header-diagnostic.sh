#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Build only; no emulator installation, network fixture, or trust-store change.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted &&
   "${GITHUB_REPOSITORY:-}" == Manantra/Immich-Vega-TV &&
   "${GITHUB_REF:-}" == refs/heads/diagnostic/vega-video-headers &&
   "${VIDEO_HEADER_BUILD_APPROVED:-}" == 1 &&
   "${VEGA_SDK_VERSION:-}" == 2.0.15159 &&
   "${SKIP_VVD_INSTALL:-}" == true &&
   "$(uname -s):$(uname -m)" == Linux:x86_64 ]] || {
  echo 'Refusing: requires approved disposable diagnostic build.' >&2; exit 1;
}
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
[[ "$(git rev-parse HEAD)" == "${GITHUB_SHA:-}" ]]
# A push admission must be a dedicated, one-file approval commit. No implicit
# build on ordinary code pushes. Bind approval to the exact reviewed parent.
request=.github/diagnostic-video-build.request
case "${GITHUB_EVENT_NAME:-}" in
  push)
    [[ "$(git diff --name-only HEAD^ HEAD)" == "$request" ]]
    [[ "$(cat "$request")" == "build-only $(git rev-parse HEAD^)" ]]
    ;;
  workflow_dispatch) ;;
  *) echo 'Unapproved event.' >&2; exit 1;;
esac
target="$root/.vega-local/ImmichVideoHeaderFixture"
[[ ! -e "$target" && ! -L "$target" ]]
mkdir -p "$(dirname "$target")"
vega project generate --template helloWorld --name ImmichVideoHeaderFixture \
  --packageId com.manantra.immichvideoheaderfixture --outputDir "$target"
cd "$target"
python3 "$root/scripts/check-video-header-manifest.py" manifest.toml
if [[ -f src/App.tsx && ! -e App.tsx ]]; then
  entry=src/App.tsx
  import='./VegaVideoHeaderProbe'
elif [[ -f App.tsx && ! -e src/App.tsx ]]; then
  entry=App.tsx
  import='./VegaVideoHeaderProbe'
else
  echo 'Unexpected template entry layout.' >&2; exit 1
fi
probe="$(dirname "$entry")/VegaVideoHeaderProbe.tsx"
[[ ! -e "$probe" && ! -L "$probe" ]]
cp "$root/tests/VegaVideoHeaderProbe.tsx" "$probe"
printf "export {default, default as App} from '%s';\n" "$import" > "$entry"
vega project update-manifest --os-min 2.0 --os-version 2.0
node "$root/scripts/configure-media.cjs"
vega project install --fix
# Pin the exact inspected media version rather than allow a floating minor.
node <<'NODE'
const fs = require('node:fs');
const p = JSON.parse(fs.readFileSync('package.json', 'utf8'));
const name = '@amazon-devices/react-native-w3cmedia';
if (!p.dependencies?.[name]) throw Error('Missing media dependency');
p.dependencies[name] = '2.3.5';
fs.writeFileSync('package.json', JSON.stringify(p, null, 2) + '\n');
NODE
npm install --no-audit --no-fund
vega project doctor
node <<'NODE'
const p=require('./package-lock.json');
const name='@amazon-devices/react-native-w3cmedia';
if(p.packages?.['node_modules/'+name]?.version !== '2.3.5' ||
  require('./node_modules/'+name+'/package.json').version !== '2.3.5')
  throw Error('Unexpected resolved media version');
NODE
node "$root/scripts/check-runtime.cjs" lock package-lock.json
python3 "$root/scripts/check-video-header-manifest.py" manifest.toml
./node_modules/.bin/tsc --noEmit --skipLibCheck
./node_modules/.bin/react-native build-vega --build-type Release --target x86_64 --max-workers 2
# Inspect the actual package, not only the source manifest.
mapfile -d '' -t packages < <(find build/x86_64-release -maxdepth 1 -type f -name '*.vpkg' -size +0c -print0)
[[ "${#packages[@]}" == 1 ]]
pkg="${packages[0]}"
vega exec vpt validate "$pkg"
scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT
vega exec vpt unpack "$pkg" --dest-path "$scratch"
mapfile -d '' -t manifests < <(find "$scratch" -type f -name manifest.toml -print0)
[[ "${#manifests[@]}" == 1 ]]
python3 "$root/scripts/check-video-header-manifest.py" "${manifests[0]}"
node "$root/scripts/check-runtime.cjs" bundle "$(dirname "${manifests[0]}")/assets/raw/keplerscript-app-config.json"
# No fixture private keys or certificate files should be packaged in build-only mode.
[[ -z "$(find "$scratch" -type f \( -iname '*.key' -o -iname '*.pem' -o -iname '*.crt' \) -print -quit)" ]]
sha256sum "$pkg"
echo 'PASS standalone diagnostic package; runtime and TLS trust not tested.'
