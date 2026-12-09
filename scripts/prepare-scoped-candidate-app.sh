#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Fresh independently identified main-UI build candidate. Never install here.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
case "${1:-}" in
  "") name=ImmichScopedCandidateApp; package=com.manantra.immichscopedcandidate ;;
  --retail-build-only) name=ImmichScopedRetailCandidateApp; package=com.manantra.immichscopedretailcandidate ;;
  --minimal-network) name=ImmichScopedMinimalNetworkApp; package=com.manantra.immichscopedminimalnet ;;
  *) echo "Unsupported candidate mode" >&2; exit 2 ;;
esac
[[ $# -le 1 ]] || exit 2
target="$root/.vega-local/$name"
grep -Fxq 'const LIVE_CONNECTIONS_ENABLED = false;' "$root/src/ImmichApp.tsx"
[[ ! -e "$target" ]] || { echo "Refusing existing candidate" >&2; exit 1; }
vega project generate --template helloWorld --name "$name" --packageId "$package" --outputDir "$target"
python3 - "$target" "$package" <<'PY'
import json,sys,tomllib
from pathlib import Path
p=Path(sys.argv[1])
m=tomllib.loads((p/"manifest.toml").read_text())
assert m["package"]["id"]==sys.argv[2]
assert [i["id"] for i in m["components"]["interactive"]]==[sys.argv[2]+".main"]
assert m["os"]["version"]["target"]=="2.0" and m["os"]["version"]["min"]=="2.0"
if sys.argv[2]=="com.manantra.immichscopedminimalnet":
    manifest=p/"manifest.toml"
    original=manifest.read_text()
    block='[[wants.module]]\nid = "/com.amazon.kepler.net.net_manager@INetManager"\n'
    assert original.count(block)==1
    assert m["wants"]=={"module":[{"id":"/com.amazon.kepler.net.net_manager@INetManager"}]}
    changed=original.replace(block,"")
    m["wants"]={}
    assert tomllib.loads(changed)==m
    manifest.write_text(changed)
j=p/"package.json";pkg=json.loads(j.read_text())
key="@react-native-async-storage/async-storage"
version="npm:@amazon-devices/react-native-async-storage__async-storage@~2.1.0"
for field in ("dependencies","overrides"):
    deps=pkg.setdefault(field,{})
    assert key not in deps or deps[key]==version
    deps[key]=version
j.write_text(json.dumps(pkg,indent=2)+"\n")
entry=p/"src/App.tsx"
assert entry.is_file() and not (p/"App.tsx").exists()
entry.write_text("export {default,default as App} from '../immich-app/ImmichScopedApp';\n")
metro=p/"metro.config.js";s=metro.read_text()
assert s.count("const config = {};")==1
metro.write_text(s.replace("const config = {};","const config = {resolver: {useWatchman: false}};"))
PY
cp -R "$root/src" "$target/immich-app"
cp "$root/native/transport/scoped/ImmichScopedApp.tsx" "$target/immich-app/"
# Preserve the existing offline video demonstration, not private video support.
(cd "$target" && node "$root/scripts/configure-media.cjs")
mkdir -p "$target/assets"
# Reuse only independently pinned / reviewed local assets; no fixture CA.
cp "$root/.vega-local/ImmichVegaTV/assets/immich-public-ca.pem" "$target/assets/"
python3 "$root/scripts/stage-public-ca.py" "$target/assets/immich-public-ca.pem"
# The existing synthetic demo asset is checked by the existing build process;
# do not copy any media from a user's library.
test "$(shasum -a 256 "$root/.vega-local/ImmichVegaTV/assets/immich-demo.mp4" | awk '{print $1}')" = 9d3a106125e5c093c89b9e91ec04eb1e3a340e77c83caf78894e09bae777004d
cp "$root/.vega-local/ImmichVegaTV/assets/immich-demo.mp4" "$target/assets/"
echo "Prepared offline gated candidate; requires the exact scoped module package before SDK typecheck."
