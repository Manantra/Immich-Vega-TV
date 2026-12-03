#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
project="$scratch/project"
mkdir -p "$scratch/bin" "$project/assets"
bash "$root/scripts/generate-demo-video.sh" "$project/assets/immich-demo.mp4"
for arch in aarch64 armv7 x86_64; do
  mkdir -p "$project/build/$arch-release"
  printf 'fake package' > "$project/build/$arch-release/immichvegatv_$arch.vpkg"
done
export TEST_FIXTURE="$project/assets/immich-demo.mp4"
cat > "$scratch/bin/vega" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
[[ "$1 $2" == 'exec vpt' ]]
case "$3" in
  info|show-contents) exit 0;;
  validate) [[ "${TEST_BAD_ABI:-0}" == 0 ]]; exit $?;;
  unpack)
    [[ "$5" == '--dest-path' ]]
    dest="$6"
    if [[ "${TEST_NESTED:-0}" == 1 ]]; then dest="$dest/unpacked-package"; fi
    mkdir -p "$dest/assets/raw"
    printf '%s\n' '{"bundles":["index.amzn__react-native-kepler-4.hermes.bundle"]}' > "$dest/assets/raw/keplerscript-app-config.json"
    title='Immich Vega TV'
    if [[ "${TEST_BAD_TITLE:-0}" == 1 ]]; then title='Unmodified template'; fi
    printf '[package]\nid = "com.manantra.immichvegatv"\ntitle = "%s"\n[[components.interactive]]\nid = "com.manantra.immichvegatv.main"\n' "$title" > "$dest/manifest.toml"
    if [[ "${TEST_MISSING:-0}" == 0 ]]; then cp "$TEST_FIXTURE" "$dest/assets/immich-demo.mp4"; fi
    ;;
  *) exit 1;;
esac
STUB
chmod +x "$scratch/bin/vega"
export PATH="$scratch/bin:$PATH"
bash "$root/scripts/verify-packages.sh" "$project"
TEST_NESTED=1 bash "$root/scripts/verify-packages.sh" "$project"
if TEST_MISSING=1 bash "$root/scripts/verify-packages.sh" "$project"; then
  echo "Expected missing packaged media to fail" >&2
  exit 1
fi
if TEST_BAD_TITLE=1 bash "$root/scripts/verify-packages.sh" "$project"; then
  echo 'Expected incorrect package title to fail' >&2; exit 1
fi
if TEST_BAD_ABI=1 bash "$root/scripts/verify-packages.sh" "$project"; then
  echo "Expected strict ABI validation failure to stop verification" >&2; exit 1
fi
echo "Package verification stub checks passed (not actual VPKG inspection)."
