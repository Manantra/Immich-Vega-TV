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
  'virtual-device start'|'device list'|'run-app '*|'device is-app-running') exit 0;;
  'device running-apps')
    printf '%s\n' com.amazon.keplerlauncherapp.main
    if [[ "${TEST_EXIT:-0}" == 0 ]]; then printf '%s\n' com.manantra.immichvegatv.main; fi
    ;;
  'device run-cmd') echo 'synthetic diagnostic';;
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
echo 'Smoke-test regression passed (simulated CLI).'
