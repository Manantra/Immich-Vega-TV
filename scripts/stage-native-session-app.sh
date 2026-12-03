#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Explicitly stage the production module in a generated main-app project.
# Live connections remain disabled. Never run on a previously built output tree.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target="$(cd "${1:?Usage: stage-native-session-app.sh PROJECT_DIR MODULE_TARBALL}" && pwd)"
archive="$(realpath "${2:?Missing module tarball}")"
[[ -s "$archive" && -f "$target/App.original.txt" && -f "$target/manifest.toml" && -d "$target/immich-app" ]] || { echo "Expected a generated Immich project and module archive" >&2; exit 1; }
[[ ! -e "$target/build" && ! -e "$target/buildinfo.json" ]] || { echo "Refusing an existing build output; move it aside before staging" >&2; exit 1; }
python3 "$root/scripts/main-component.py" "$target/manifest.toml" >/dev/null
python3 - "$target" <<'PY'
import sys
from pathlib import Path
import json
target = Path(sys.argv[1])
p = json.loads((target / "package.json").read_text())
assert not any("immichtransportprobe" in k.lower() for k in p.get("dependencies", {})), "Diagnostic module not allowed"
assets = target / "assets"
assert not any("transport-probe" in f.name.lower() or f.suffix.lower() == ".key" or (f.suffix.lower() == ".pem" and f.name != "immich-public-ca.pem") for f in assets.rglob("*")), "Unexpected test certificate or key"
PY
if [[ -f "$target/src/App.tsx" && ! -f "$target/App.tsx" ]]; then
  entry="$target/src/App.tsx"
  import="../immich-app/ImmichNativeApp"
elif [[ -f "$target/App.tsx" && ! -f "$target/src/App.tsx" ]]; then
  entry="$target/App.tsx"
  import="./immich-app/ImmichNativeApp"
else
  echo "Ambiguous generated App entry" >&2; exit 1
fi
python3 "$root/scripts/stage-public-ca.py" "$target/assets/immich-public-ca.pem"
cp -R "$root/src/." "$target/immich-app/"
cp "$root/native/transport/session/ImmichNativeApp.tsx" "$target/immich-app/ImmichNativeApp.tsx"
(cd "$target" && npm install --no-audit --no-fund "$archive")
node - "$target/package.json" <<'NODE'
const p=require(process.argv[2]);
if(!p.dependencies?.['@amazon-devices/immichtransport'] || p.dependencies?.['@amazon-devices/immichtransportprobe']) throw Error('Unexpected native dependency');
NODE
printf '%s\n' "export {default, default as App} from '$import';" > "$entry"
echo "Staged native session module; live connections remain disabled."
