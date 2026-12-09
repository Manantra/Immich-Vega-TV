#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Run the complete hosted suite orchestration using only fake SDK/Appium commands.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
repo="$scratch/repo"
mkdir -p "$repo/scripts" "$repo/src" "$repo/tests" "$scratch/bin"
cp "$root/scripts/run-vvd-ui.sh" "$root/scripts/vvd-ci-target.sh" "$repo/scripts/"
printf '%s\n' 'const LIVE_CONNECTIONS_ENABLED = false;' > "$repo/src/ImmichApp.tsx"
touch "$repo/tests/vvd-offline-ui-v2.py"
export TEST_RUNNING="$scratch/running" TEST_CALLS="$scratch/calls"
export TEST_PYTHON="$scratch/fake-python" TEST_BIN="$scratch/bin"
cat > "$scratch/bin/vega" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
case "$*" in
  'exec vda devices'|'exec vda devices -l')
    printf 'List of devices attached\nemulator-5554\tdevice transport_id:9\n' ;;
  'exec vda -s emulator-5554 get-state'|'exec vda -t 9 get-state') echo device ;;
  'device info --device emulator-5554')
    echo '{"simulated":true,"profile":"tv","os":"vega","architecture":"x86_64","deviceName":"emulator-5554"}' ;;
  'exec which vda') printf '%s/vda\n' "$TEST_BIN" ;;
  'device installed-apps --device emulator-5554') echo com.manantra.immichvegatv.main ;;
  'device running-apps --device emulator-5554')
    echo com.amazon.keplerlauncherapp.main
    if [[ -f "$TEST_RUNNING" ]]; then echo com.manantra.immichvegatv.main; fi ;;
  'device terminate-app --device emulator-5554 --appName com.manantra.immichvegatv.main')
    echo terminate >> "$TEST_CALLS"
    if [[ "${TEST_STUCK:-0}" != 1 ]]; then rm -f "$TEST_RUNNING"; fi ;;
  'exec vda -s emulator-5554 shell touch /tmp/automation-toolkit.enable') echo toolkit >> "$TEST_CALLS" ;;
  *) echo "Unexpected Vega fixture command" >&2; exit 97 ;;
esac
STUB
cat > "$scratch/bin/python3" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
[[ "$#" == 3 && "$1" == -m && "$2" == venv ]]
mkdir -p "$3/bin"
cp "$TEST_PYTHON" "$3/bin/python"
printf '#!/usr/bin/env bash\nexit 0\n' > "$3/bin/pip"
chmod +x "$3/bin/python" "$3/bin/pip"
STUB
cat > "$TEST_PYTHON" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
[[ "$1" == -u && "$2" == */tests/vvd-offline-ui-v2.py ]]
[[ ! -e "$TEST_RUNNING" ]]
[[ "$IMMICH_UI_SCREENSHOTS" == */ui-screenshots/"$IMMICH_UI_SCENARIO" ]]
if [[ "$IMMICH_UI_SCENARIO" == quality-main ]]; then [[ "${IMMICH_QUALITY_APPROVED:-}" == 1 ]]; fi
echo "scenario:$IMMICH_UI_SCENARIO" >> "$TEST_CALLS"
touch "$TEST_RUNNING"
[[ "$IMMICH_UI_SCENARIO" != "${TEST_FAIL_SCENARIO:-}" ]]
STUB
cat > "$scratch/bin/npm" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
echo npm >> "$TEST_CALLS"
exit 0
STUB
cat > "$scratch/bin/appium" <<'STUB'
#!/usr/bin/env bash
if [[ "$1" == --address ]]; then exec /bin/sleep 120; fi
exit 0
STUB
printf '#!/usr/bin/env bash\necho \x27{"value":{"ready":true}}\x27\n' > "$scratch/bin/curl"
printf '#!/usr/bin/env bash\nexit 0\n' > "$scratch/bin/sleep"
chmod +x "$scratch/bin/"* "$TEST_PYTHON"
export PATH="$scratch/bin:$PATH"
export GITHUB_ACTIONS=true RUNNER_ENVIRONMENT=github-hosted IMMICH_DISPOSABLE_CI=1
export GITHUB_ENV="$scratch/github-env" IMMICH_CI_DEVICE_SERIAL=emulator-5554 IMMICH_CI_TRANSPORT_ID=9
export IMMICH_UI_DEVICE_SERIAL=emulator-5554 IMMICH_UI_HOSTED_SUITE=1 IMMICH_RESET_APPROVED=1
unset IMMICH_UI_SCENARIO
reset_fixture() { : > "$TEST_CALLS"; touch "$TEST_RUNNING"; }
run_suite() { bash "$repo/scripts/run-vvd-ui.sh" > "$scratch/result" 2>&1; }
reset_fixture
run_suite || { cat "$scratch/result"; exit 1; }
expected=$'scenario:full\nscenario:extended-demo\nscenario:fullscreen\nscenario:server-setup-de\nscenario:preferences-reset\nscenario:server-setup\nscenario:quality-main'
[[ "$(grep '^scenario:' "$TEST_CALLS")" == "$expected" ]]
[[ "$(grep -c '^npm$' "$TEST_CALLS")" == 1 ]]
[[ "$(grep -c '^terminate$' "$TEST_CALLS")" == 7 ]]
grep -Fxq 'PASS: all 7 offline UI scenario(s) completed.' "$scratch/result"
reset_fixture
if TEST_FAIL_SCENARIO=extended-demo run_suite; then echo 'Failure was hidden' >&2; exit 1; fi
[[ "$(grep '^scenario:' "$TEST_CALLS")" == $'scenario:full\nscenario:extended-demo' ]]
! grep -Fq 'PASS: all' "$scratch/result" || exit 1
reset_fixture
if TEST_STUCK=1 run_suite; then echo 'Stuck component was accepted' >&2; exit 1; fi
! grep -q '^scenario:' "$TEST_CALLS" || exit 1
grep -Fq 'Previous app session did not stop.' "$scratch/result"
echo 'PASS hosted suite order, shared provisioning, failure propagation and cold-start guard (simulated CLI)'
