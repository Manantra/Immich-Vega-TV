#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
mkdir "$scratch/bin"
printf 'fake package' > "$scratch/app.vpkg"
cat > "$scratch/bin/vega" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
case "$1 $2" in
  'virtual-device start'|'device list'|'device is-app-running'|'device launch-app') exit 0;;
  'device install-app')
    if [[ "${TEST_TRANSPORT:-0}" == 1 ]]; then echo 'Incomplete: error: closed' >&2; exit 254; fi
    exit 0;;
  'device running-apps')
    printf '%s\n' com.amazon.keplerlauncherapp.main
    if [[ "${TEST_EXIT:-0}" == 0 ]]; then printf '%s\n' com.manantra.immichvegatv.main; fi
    ;;
  'exec vda')
    if [[ "$3" == wait-for-device ]]; then exit 0; fi
    if [[ "$3 $4 $5" == 'shell echo IMMICH_VVD_READY' ]]; then echo IMMICH_VVD_READY; else echo 'synthetic diagnostic'; fi;;
  *) exit 1;;
esac
STUB
printf '#!/usr/bin/env bash\nexit 0\n' > "$scratch/bin/sleep"
chmod +x "$scratch/bin/"*
export PATH="$scratch/bin:$PATH"
bash "$root/scripts/smoke-vvd.sh" "$scratch/app.vpkg" com.manantra.immichvegatv.main
if TEST_EXIT=1 bash "$root/scripts/smoke-vvd.sh" "$scratch/app.vpkg" com.manantra.immichvegatv.main; then
  echo 'Expected exited app to fail despite CLI status 0' >&2
  exit 1
fi
set +e
TEST_TRANSPORT=1 bash "$root/scripts/smoke-vvd.sh" "$scratch/app.vpkg" com.manantra.immichvegatv.main
status=$?
set -e
[[ "$status" == 2 ]] || { echo "Expected transport failure exit 2, got $status" >&2; exit 1; }
echo 'Smoke-test regression passed (simulated CLI).'
