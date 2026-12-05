#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
mkdir "$scratch/bin"
printf 'fake package' > "$scratch/app_x86_64.vpkg"
cat > "$scratch/bin/vega" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' "$*" >> "$TEST_CALLS"
case "$*" in
  'exec vda devices'|'exec vda devices -l')
    echo 'List of devices attached'
    if [[ -f "$TEST_STARTED" || "${TEST_PREEXISTING:-0}" == 1 ]]; then
      if [[ "$*" == 'exec vda devices -l' ]]; then
        printf '%s\n' "${TEST_LONG_DEVICES:-${TEST_DEVICES:-emulator-5554 device transport_id:9}}"
      else
        printf '%s\n' "${TEST_DEVICES:-emulator-5554 device}"
      fi
    fi ;;
  'exec vda -s emulator-5554 get-state')
    if [[ "${TEST_ALIAS_ERROR:-0}" == 1 ]]; then exit 1; fi
    echo "${TEST_ALIAS_STATE:-device}" ;;
  'exec vda -t 9 get-state')
    if [[ "${TEST_TRANSPORT_ERROR:-0}" == 1 ]]; then exit 1; fi
    echo "${TEST_TRANSPORT_STATE:-device}" ;;
  'device info --device emulator-5554')
    if [[ "${TEST_INFO_ERROR:-0}" == 1 ]]; then exit 1; fi
    if [[ "${TEST_INVALID_JSON:-0}" == 1 ]]; then echo "not json"; exit 0; fi
    printf '{"simulated":%s,"profile":"%s","os":"%s","architecture":"%s","deviceName":"%s","idme":"%s","hostname":"private-fixture-host"}\n' "${TEST_SIMULATED:-true}" "${TEST_PROFILE:-tv}" "${TEST_OS:-vega}" "${TEST_ARCH:-x86_64}" "${TEST_DEVICE_NAME:-emulator-5554}" "${TEST_IDME:-}" ;;
  'exec vpt validate '*)
    printf '%s\n' "${TEST_VALIDATION:-manifest validation found 0 errors}"
    if [[ "${TEST_VPT_EXIT:-0}" != 0 ]]; then exit 1; fi ;;
  'exec vpt show-contents '*)
    printf '%s\n' "${TEST_CONTENTS:-manifest.toml}" ;;
  'exec vpt dump '*)
    printf '[package]\nid="com.manantra.immichvegatv"\n[[components.interactive]]\nid="%s"\n' "${TEST_COMPONENT:-com.manantra.immichvegatv.main}" > "${@: -1}" ;;
  'virtual-device start'|'virtual-device start --no-gui') touch "$TEST_STARTED" ;;
  'exec vda -s emulator-5554 shell echo IMMICH_VVD_READY')
    if [[ "${TEST_SHELL_ERROR:-0}" == 1 ]]; then exit 1; fi
    echo IMMICH_VVD_READY ;;
  'device install-app '*)
    [[ "${*: -2}" == '--device emulator-5554' ]]
    if [[ "${TEST_TRANSPORT:-0}" == 1 ]]; then echo 'Incomplete: error: closed' >&2; exit 254; fi ;;
  'device launch-app --device emulator-5554 --appName com.manantra.immichvegatv.main'|'device is-app-running --device emulator-5554 --appName com.manantra.immichvegatv.main') exit 0 ;;
  'device running-apps --device emulator-5554')
    echo com.amazon.keplerlauncherapp.main
    if [[ "${TEST_EXIT:-0}" == 0 ]]; then echo com.manantra.immichvegatv.main; fi ;;
  'exec vda -s emulator-5554 shell loggingctl log -v com.manantra.immichvegatv'*)
    echo 'TypeError: synthetic diagnostic'
    echo 'Authorization: secret-fixture' ;;
  'exec vda -s emulator-5554 shell loggingctl vault --ls SYSTEM_TOMBSTONE/acr')
    echo '{"artifacts":["1#crash_1_2_3_4_5_com_manantra_immichvegatv.acr","1#crash_1_2_3_4_5_com_manantra_immichvegatv.acr","2#crash_1_2_3_4_5_other.acr"]}' ;;
  'exec vda -s emulator-5554 shell loggingctl vault --cat SYSTEM_TOMBSTONE 1')
    printf 'TypeError: synthetic diagnostic\0Authorization: secret-fixture\0' ;;
  *) echo "Unexpected command: $*" >&2; exit 97 ;;
esac
STUB
printf '#!/usr/bin/env bash\nexit 0\n' > "$scratch/bin/sleep"
chmod +x "$scratch/bin/"*
export PATH="$scratch/bin:$PATH"
export GITHUB_ACTIONS=true RUNNER_ENVIRONMENT=github-hosted IMMICH_DISPOSABLE_CI=1
export GITHUB_ENV="$scratch/github-env" TEST_STARTED="$scratch/started" TEST_CALLS="$scratch/calls"
reset() { rm -f "$TEST_STARTED"; : > "$TEST_CALLS"; : > "$GITHUB_ENV"; }
run() { env "$@" bash "$root/scripts/smoke-vvd.sh" "$scratch/app_x86_64.vpkg" com.manantra.immichvegatv.main; }
expect() {
  local expected="$1"; shift
  local code=0
  "$@" > "$scratch/result" 2>&1 || code=$?
  if [[ "$code" != "$expected" ]]; then cat "$scratch/result"; echo "Expected $expected, got $code" >&2; exit 1; fi
  if grep -Eq 'secret-fixture|private-fixture-host|TESTDSN000001' "$scratch/result"; then echo 'Sensitive log leaked' >&2; exit 1; fi
}
no_install() { if grep -Eq '^device (install-app|launch-app)' "$TEST_CALLS"; then echo 'Unexpected device mutation' >&2; exit 1; fi; }
reset; expect 0 run
grep -Fxq 'IMMICH_CI_DEVICE_SERIAL=emulator-5554' "$GITHUB_ENV"
grep -Fxq 'IMMICH_UI_DEVICE_SERIAL=emulator-5554' "$GITHUB_ENV"
grep -Fxq 'IMMICH_CI_TRANSPORT_ID=9' "$GITHUB_ENV"
# Collector must use the recorded verified CI serial and only own reports.
export IMMICH_CI_DEVICE_SERIAL=emulator-5554 IMMICH_CI_TRANSPORT_ID=9
expect 0 bash "$root/scripts/collect-vvd-crash.sh"
[[ "$(grep -c 'vault --cat' "$TEST_CALLS")" == 1 ]]
grep -q 'TypeError: synthetic diagnostic' "$scratch/result"
expect 1 env IMMICH_CI_DEVICE_SERIAL=unknown bash "$root/scripts/collect-vvd-crash.sh"
expect 1 env IMMICH_CI_TRANSPORT_ID=8 bash "$root/scripts/collect-vvd-crash.sh"
unset IMMICH_CI_TRANSPORT_ID
reset; expect 1 run TEST_EXIT=1
reset; expect 2 run TEST_TRANSPORT=1
reset; expect 1 run IMMICH_DISPOSABLE_CI=0; [[ ! -s "$TEST_CALLS" ]]
reset; expect 1 run RUNNER_ENVIRONMENT=self-hosted; [[ ! -s "$TEST_CALLS" ]]
reset; expect 1 run TEST_PREEXISTING=1; no_install
reset; expect 1 run TEST_COMPONENT=com.manantra.immichvegatv.other; no_install
reset; expect 1 run TEST_VALIDATION='ABI check failed'; no_install
reset; expect 1 run TEST_VPT_EXIT=1; no_install
reset; expect 1 run TEST_CONTENTS=bundle/index.hermes.bundle; no_install
reset; expect 1 run TEST_CONTENTS=$'manifest.toml\nlib/x86_64/libTest.so'; no_install
reset; expect 1 run TEST_VALIDATION=$'manifest validation found 0 errors\nstarting ABI validation ...'; no_install
reset; expect 1 run TEST_VALIDATION=$'manifest validation found 0 errors\nABI validation passed!\ndlopen usage'; no_install
reset; expect 0 run TEST_CONTENTS=$'manifest.toml\nlib/x86_64/libTest.so' TEST_VALIDATION=$'manifest validation found 0 errors\nstarting ABI validation ...\nABI validation passed!'

reset; expect 2 run TEST_DEVICES=$'emulator-5554 device\nemulator-5556 device'; no_install
reset; expect 2 run TEST_OS=android; no_install
grep -Fq 'identity checks failed: os.' "$scratch/result"
reset; expect 2 run TEST_PROFILE=phone; no_install
grep -Fq 'identity checks failed: profile.' "$scratch/result"
reset; expect 2 run TEST_DEVICE_NAME=wrong; no_install
grep -Fq 'identity checks failed: deviceName.' "$scratch/result"
reset; expect 2 run TEST_INFO_ERROR=1; no_install
grep -Fq 'device info query failed.' "$scratch/result"
reset; expect 2 run TEST_INVALID_JSON=1; no_install
grep -Fq 'device info is not valid JSON.' "$scratch/result"
reset; expect 2 run TEST_ALIAS_ERROR=1; no_install
grep -Fq 'alias state query failed.' "$scratch/result"
reset; expect 2 run TEST_ALIAS_STATE=offline; no_install
reset; expect 2 run TEST_TRANSPORT_ERROR=1; no_install
grep -Fq 'transport state query failed.' "$scratch/result"
reset; expect 2 run TEST_TRANSPORT_STATE=offline; no_install
reset; expect 2 run TEST_LONG_DEVICES='emulator-5554 device'; no_install
reset; expect 2 run TEST_LONG_DEVICES='emulator-5554 device transport_id:9 transport_id:10'; no_install
reset; expect 2 run TEST_LONG_DEVICES='emulator-5554 device transport_id:0'; no_install
reset; expect 2 run TEST_LONG_DEVICES='physical123 device transport_id:9'; no_install
reset; expect 2 run IMMICH_CI_TRANSPORT_ID=8; no_install
reset; expect 2 run TEST_SHELL_ERROR=1; no_install
grep -Fq 'verified device shell did not respond.' "$scratch/result"
reset; expect 0 run TEST_LONG_DEVICES=$'emulator-5554 device transport_id:9\r'

reset; expect 2 run TEST_ARCH=aarch64; no_install
reset; expect 2 run TEST_SIMULATED=false; no_install
reset; expect 2 run TEST_DEVICES='emulator-5554 offline'; no_install
echo 'PASS disposable CI smoke and crash collection regression (simulated CLI).'
