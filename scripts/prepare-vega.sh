#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target="$root/.vega-local/ImmichVegaTV"
command -v vega >/dev/null || { echo "Install Vega SDK 2.0 first." >&2; exit 1; }
command -v node >/dev/null || { echo "Install Node.js first." >&2; exit 1; }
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
if [[ "$entry" == "$target/src/App.tsx" ]]; then
  printf '%s\n' "export {default} from '../immich-app/ImmichApp';" > "$entry"
else
  printf '%s\n' "export {default} from './immich-app/ImmichApp';" > "$entry"
fi
cd "$target"
vega project update-manifest --os-min 2.0 --os-version 2.0
echo "Prepared $target. Inspect the generated manifest, then run npm install and npm run build:app in that directory."
