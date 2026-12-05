#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Run only against the disposable offline test device after strict liveness.
set -euo pipefail
if [[ "${IMMICH_UI_SCENARIO:-}" == scoped-navigation && "${IMMICH_SCOPED_NAV_APPROVED:-}" != 1 ]]; then
  echo "Scoped navigation requires the approved test runner" >&2
  exit 1
fi
if [[ "${IMMICH_UI_SCENARIO:-}" == preferences-reset && "${IMMICH_RESET_APPROVED:-}" != 1 ]]; then
  echo "Preference reset scenario requires explicit approval" >&2
  exit 1
fi
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Official Appium capability accepts vda://<serial>. Never let a second
# (e.g. Android TV) emulator become an implicit test target.
serial="${IMMICH_UI_DEVICE_SERIAL:-}"
hosted_ci=0
if [[ "${GITHUB_ACTIONS:-}" == true ]]; then
  source "$root/scripts/vvd-ci-target.sh"
  require_disposable_ci || exit 1
  [[ -n "${IMMICH_CI_DEVICE_SERIAL:-}" && "$serial" == "$IMMICH_CI_DEVICE_SERIAL" ]] || {
    echo "UI test requires the admitted hosted VVD target." >&2; exit 1;
  }
  require_ci_target "$serial" || exit 1
  hosted_ci=1
else
  listing="$(vega exec vda devices)"
  if [[ -z "$serial" ]]; then
    serial="$(printf '%s\n' "$listing" | awk 'NF==2 && $2=="device" {print $1}')"
  fi
  if [[ ! "$serial" =~ ^[A-Za-z0-9._:-]+$ ]] || ! printf '%s\n' "$listing" | awk -v s="$serial" 'NF==2 && $1==s && $2=="device" {n++} END {exit n!=1}'; then
    echo "Specify exactly one online Vega simulator with IMMICH_UI_DEVICE_SERIAL" >&2
    exit 1
  fi
  [[ "$(vega exec vda -s "$serial" get-serialno)" == "$serial" ]] || { echo "VDA serial mismatch" >&2; exit 1; }
  vega device info --device "$serial" | jq -e --arg serial "$serial" '.simulated == true and .profile == "tv" and .os == "vega" and .deviceName == $serial' >/dev/null
fi
# The fixed multi-scenario suite may change/reset synthetic preferences.
# Never enable it for a developer device or combine it with probe scenarios.
suite="${IMMICH_UI_HOSTED_SUITE:-0}"
case "$suite" in
  0) scenarios=("${IMMICH_UI_SCENARIO:-full}") ;;
  1)
    [[ "$hosted_ci" == 1 && -z "${IMMICH_UI_SCENARIO:-}" &&
       "${IMMICH_RESET_APPROVED:-}" == 1 ]] || {
      echo "Hosted suite requires disposable CI, explicit reset approval and no scenario override." >&2
      exit 1
    }
    scenarios=(full extended-demo fullscreen server-setup-de preferences-reset server-setup)
    # This suite is for the generated main app with the live-login gate closed.
    grep -Fxq 'const LIVE_CONNECTIONS_ENABLED = false;' "$root/src/ImmichApp.tsx" || {
      echo "Hosted suite requires the locked offline main app." >&2; exit 1
    }
    echo "Hosted offline suite: ${scenarios[*]}"
    ;;
  *) echo "Invalid hosted suite option." >&2; exit 1 ;;
esac
# The existing MemoryMonitor deliberately profiles emulator-5554 only.
case "${IMMICH_UI_SCENARIO:-}" in
  media-probe|video-memory) [[ "$serial" == emulator-5554 ]] || { echo "Memory monitor target mismatch" >&2; exit 1; } ;;
esac
export IMMICH_UI_DEVICE_SERIAL="$serial"
echo "Verified simulated Vega TV: $serial"
if [[ "${1:-}" == "--preflight-only" && $# == 1 ]]; then exit 0; fi
if [[ $# != 0 ]]; then echo "Usage: run-vvd-ui.sh [--preflight-only]" >&2; exit 1; fi
scratch="$(mktemp -d)"
server_pid=""
cleanup() {
  if [[ -n "$server_pid" ]]; then
    kill "$server_pid" 2>/dev/null || true
    wait "$server_pid" 2>/dev/null || true
  fi
  rm -rf "$scratch"
}
trap cleanup EXIT
export APPIUM_HOME="$scratch/appium-home"
export PATH="$scratch/npm/bin:$(dirname "$(vega exec which vda)"):$PATH"
npm install --global --prefix "$scratch/npm" --no-audit --no-fund appium@2.2.2
appium --version
appium driver install --source=npm @amazon-devices/appium-kepler-driver@3.30.0
appium driver list --installed
python3 -m venv "$scratch/python"
"$scratch/python/bin/pip" install --disable-pip-version-check Appium-Python-Client==6.7.0 selenium==4.54.0
"$scratch/python/bin/pip" show Appium-Python-Client
vega exec vda devices
appium --address 127.0.0.1 --port 4723 > "$scratch/appium.log" 2>&1 &
server_pid=$!
ready=0
for attempt in {1..30}; do
  if curl -fsS --max-time 2 http://127.0.0.1:4723/status | jq -e '.value.ready == true' >/dev/null; then
    ready=1
    break
  fi
  kill -0 "$server_pid" 2>/dev/null || break
  sleep 2
done
[[ "$ready" == 1 ]] || { echo "Appium server did not become ready" >&2; tail -n 40 "$scratch/appium.log"; exit 1; }
# Reuse the Appium environment, but create a new component and session per
# scenario. Stop on the first failure; never report a partial suite as green.
run_one() {
  local scenario="$1" component running limit
  component=com.manantra.immichvegatv.main
  case "$scenario" in
    media-probe) component=com.manantra.immichvegatv.mediaprobe.main ;;
    quality-probe|scoped-navigation) component=com.manantra.immichvegatv.netprobe.main ;;
  esac
  if [[ "$hosted_ci" == 1 ]]; then
    require_ci_target "$serial" || return 1
  else
    vega device info --device "$serial" | jq -e '.simulated == true and .profile == "tv"' >/dev/null || return 1
  fi
  vega device installed-apps --device "$serial" | grep -Fx "$component" >/dev/null || return 1
  # Start a fresh component without clearing its stored preferences.
  running="$(vega device running-apps --device "$serial")" || return 1
  if printf '%s\n' "$running" | grep -Fxq "$component"; then
    vega device terminate-app --device "$serial" --appName "$component" || return 1
    # Require the old component to disappear before creating a new session.
    local stopped=0
    for attempt in {1..10}; do
      running="$(vega device running-apps --device "$serial")" || return 1
      if ! printf '%s\n' "$running" | grep -Fxq "$component"; then
        stopped=1
        break
      fi
      sleep 1
    done
    [[ "$stopped" == 1 ]] || { echo "Previous app session did not stop." >&2; return 1; }
  fi
  if [[ "$hosted_ci" == 1 ]]; then
    require_ci_target "$serial" || return 1
  fi
  vega exec vda -s "$serial" shell "touch /tmp/automation-toolkit.enable" || return 1
  limit=180
  if [[ "$scenario" == video-memory ]]; then limit=300; fi
  echo "BEGIN offline UI scenario: $scenario"
  if [[ "$suite" == 1 ]]; then
    # Appium captures are raw diagnostic evidence, not visual acceptance.
    export IMMICH_UI_SCREENSHOTS="$root/ui-screenshots/$scenario"
    if [[ -e "$IMMICH_UI_SCREENSHOTS" ]]; then
      echo "Refusing to overwrite existing scenario screenshots." >&2; return 1
    fi
  fi
  if ! IMMICH_UI_SCENARIO="$scenario" timeout "$limit" "$scratch/python/bin/python" -u "$root/tests/vvd-offline-ui-v2.py"; then
    echo "Offline UI scenario failed: $scenario; last Appium diagnostics:" >&2
    grep -Eiv 'authorization|bearer|password|api.?key|access.?token|refresh.?token|cookie|secret' "$scratch/appium.log" | tail -n 80 || true
    return 1
  fi
  echo "PASS: offline UI scenario completed: $scenario"
}
for scenario in "${scenarios[@]}"; do
  run_one "$scenario" || exit 1
done
echo "PASS: all ${#scenarios[@]} offline UI scenario(s) completed."
