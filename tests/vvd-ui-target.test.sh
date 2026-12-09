#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
cat > "$scratch/vega" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
case "$*" in
  'exec vda devices'|'exec vda devices -l')
    printf 'List of devices attached\n%s\n' "$TEST_DEVICES" ;;
  'exec vda -s emulator-5554 get-state'|'exec vda -t 9 get-state') echo device ;;
  'exec vda -s emulator-5554 get-serialno')
    printf '%s\n' "${TEST_SERIAL_REPLY:-emulator-5554}" ;;
  'exec vda -s emulator-5556 get-serialno')
    echo emulator-5556 ;;
  'device info --device emulator-5554')
    printf '%s\n' "$TEST_INFO" ;;
  'device installed-apps --device emulator-5554')
    printf '%s\n' "${TEST_INSTALLED:-com.manantra.immichscopedminimalnet.main}" ;;
  'exec vda -s emulator-5554 shell vlcm list --app-id com.manantra.immichscopedminimalnet.main')
    printf '%s\n' 'application type pid id state'
    if [[ -n "${TEST_CANDIDATE_STATE:-}" ]]; then printf '%s\n' "$TEST_CANDIDATE_STATE"; fi ;;
  'exec vda -s emulator-5554 shell test -e /tmp/automation-toolkit.enable')
    exit 1 ;;
  'device info --device emulator-5556')
    echo '{"simulated":true,"profile":"tv","os":"android","deviceName":"emulator-5556"}' ;;
  *) echo "Unexpected command: $*" >&2; exit 97 ;;
esac
STUB
cat > "$scratch/uname" <<'STUB'
#!/usr/bin/env bash
echo Darwin
STUB
cat > "$scratch/sysctl" <<'STUB'
#!/usr/bin/env bash
echo "${TEST_PRESSURE:-1}"
STUB
chmod +x "$scratch/vega" "$scratch/uname" "$scratch/sysctl"
export PATH="$scratch:$PATH"
export TEST_DEVICES=$'emulator-5554\tdevice\nemulator-5556\tdevice'
unset GITHUB_ACTIONS RUNNER_ENVIRONMENT IMMICH_DISPOSABLE_CI IMMICH_CI_DEVICE_SERIAL
export IMMICH_UI_SCENARIO=browse-focus
export TEST_INFO='{"simulated":true,"profile":"tv","os":"vega","deviceName":"emulator-5554"}'
check() { IMMICH_UI_DEVICE_SERIAL="$1" bash "$root/scripts/run-vvd-ui.sh" --preflight-only; }
reject() { if check "$1"; then echo "Unexpected target accepted: $1" >&2; exit 1; fi; }
check emulator-5554
reject ""
reject emulator-5556
reject unknown
TEST_SERIAL_REPLY=unexpected reject emulator-5554
TEST_INFO='{"simulated":false,"profile":"tv","os":"vega","deviceName":"emulator-5554"}' reject emulator-5554
TEST_DEVICES=$'emulator-5554\toffline' reject emulator-5554
TEST_DEVICES=$'emulator-5554\tdevice' check ""
# Hosted tests must share the same alias/transport admission as smoke.
export GITHUB_ACTIONS=true RUNNER_ENVIRONMENT=github-hosted IMMICH_DISPOSABLE_CI=1
export GITHUB_ENV="$scratch/github-env" IMMICH_CI_DEVICE_SERIAL=emulator-5554 IMMICH_CI_TRANSPORT_ID=9
export TEST_DEVICES=$'emulator-5554\tdevice transport_id:9'
export TEST_INFO='{"simulated":true,"profile":"tv","os":"vega","architecture":"x86_64","deviceName":"emulator-5554","idme":"TESTDSN000001"}'
check emulator-5554
IMMICH_CI_TRANSPORT_ID=8 reject emulator-5554
IMMICH_CI_TRANSPORT_ID= reject emulator-5554
reject ""
IMMICH_CI_DEVICE_SERIAL=emulator-5556 reject emulator-5554
RUNNER_ENVIRONMENT=self-hosted reject emulator-5554
TEST_DEVICES=$'emulator-5554\tdevice\nemulator-5556\tdevice' reject emulator-5554
# Plan admission is read-only and runs no Appium process or device mutation.
suite_check() {
  IMMICH_UI_HOSTED_SUITE=1 IMMICH_UI_DEVICE_SERIAL=emulator-5554     bash "$root/scripts/run-vvd-ui.sh" --preflight-only
}
suite_reject() {
  if suite_check; then echo "Unexpected hosted suite admission" >&2; exit 1; fi
}
IMMICH_RESET_APPROVED=1 IMMICH_UI_SCENARIO= suite_check > "$scratch/plan"
grep -Fxq 'Hosted offline suite: full extended-demo fullscreen server-setup-de preferences-reset server-setup quality-main' "$scratch/plan"
IMMICH_RESET_APPROVED=0 IMMICH_UI_SCENARIO= suite_reject
IMMICH_RESET_APPROVED=1 IMMICH_UI_SCENARIO=video-memory suite_reject
IMMICH_RESET_APPROVED=1 IMMICH_UI_SCENARIO= IMMICH_CI_TRANSPORT_ID=8 suite_reject
GITHUB_ACTIONS=false IMMICH_RESET_APPROVED=1 IMMICH_UI_SCENARIO= suite_reject
echo 'PASS serial-bound UI target and hosted suite admission'

# Independent candidate mode is opt-in, local, ARM64 and read-only in preflight.
unset GITHUB_ACTIONS RUNNER_ENVIRONMENT IMMICH_DISPOSABLE_CI IMMICH_CI_DEVICE_SERIAL
export IMMICH_UI_MINIMAL_NETWORK=1 IMMICH_MINIMAL_UI_APPROVED=1
export IMMICH_UI_SCENARIO=fullscreen IMMICH_UI_HOSTED_SUITE=0
export TEST_DEVICES=$'emulator-5554\tdevice'
export TEST_INFO='{"simulated":true,"profile":"tv","os":"vega","architecture":"aarch64","deviceName":"emulator-5554"}'
check emulator-5554 > "$scratch/candidate-plan"
grep -Fxq 'Minimal-network target: com.manantra.immichscopedminimalnet.main' "$scratch/candidate-plan"
IMMICH_MINIMAL_UI_APPROVED=0 reject emulator-5554
IMMICH_UI_MINIMAL_NETWORK=2 reject emulator-5554
IMMICH_UI_SCENARIO=preferences-reset reject emulator-5554
IMMICH_UI_SCENARIO=video-memory reject emulator-5554
IMMICH_UI_SCENARIO=quality-main IMMICH_QUALITY_APPROVED=0 reject emulator-5554
IMMICH_UI_SCENARIO=quality-main IMMICH_QUALITY_APPROVED=1 check emulator-5554
IMMICH_UI_HOSTED_SUITE=1 reject emulator-5554
GITHUB_ACTIONS=true reject emulator-5554
TEST_PRESSURE=2 reject emulator-5554
TEST_INSTALLED=com.manantra.immichvegatv.main reject emulator-5554
TEST_CANDIDATE_STATE='com.manantra.immichscopedminimalnet.main I 123 9 VISIBLE' reject emulator-5554
TEST_CANDIDATE_STATE='com.manantra.immichscopedminimalnet.main I 123 9 NOT_VISIBLE' reject emulator-5554
TEST_CANDIDATE_STATE='unrecognized output' reject emulator-5554
TEST_DEVICES=$'emulator-5554\tdevice\nemulator-5556\toffline' reject emulator-5554
TEST_INFO='{"simulated":true,"profile":"tv","os":"vega","architecture":"armv7","deviceName":"emulator-5554"}' reject emulator-5554
reject ""
echo 'PASS isolated minimal-network candidate preflight and refusal cases'

# A missing toolkit flag must stop before npm/venv/server provisioning.
if IMMICH_UI_DEVICE_SERIAL=emulator-5554 bash "$root/scripts/run-vvd-ui.sh" > "$scratch/missing-toolkit" 2>&1; then
  echo 'Missing toolkit accepted' >&2; exit 1
fi
grep -Fxq 'Automation toolkit must already be enabled for this candidate.' "$scratch/missing-toolkit"
echo 'PASS absent toolkit stops before full runner provisioning'
