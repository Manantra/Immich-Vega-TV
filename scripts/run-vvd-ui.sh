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
candidate="${IMMICH_UI_MINIMAL_NETWORK:-0}"
case "$candidate" in
  0) ;;
  1)
    [[ "${GITHUB_ACTIONS:-}" != true && "${IMMICH_UI_HOSTED_SUITE:-0}" == 0 &&
       "${IMMICH_MINIMAL_UI_APPROVED:-}" == 1 && "$serial" == emulator-5554 ]] || {
      echo "Minimal-network UI requires explicit local candidate approval and serial." >&2; exit 1;
    }
    case "${IMMICH_UI_SCENARIO:-}" in
      full|extended-demo|fullscreen|server-setup-de|server-setup|slideshow|video|quality-main) ;;
      *) echo "Unsupported minimal-network UI scenario." >&2; exit 1 ;;
    esac
    grep -Fxq 'const LIVE_CONNECTIONS_ENABLED = false;' "$root/src/ImmichApp.tsx" || exit 1
    [[ "$(uname -s)" == Darwin && "$(sysctl -n kern.memorystatus_vm_pressure_level)" == 1 ]] || {
      echo "Minimal-network UI requires normal Mac memory pressure." >&2; exit 1;
    }
    ;;
  *) echo "Invalid minimal-network candidate mode." >&2; exit 1 ;;
esac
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
    scenarios=(full extended-demo fullscreen server-setup-de preferences-reset server-setup quality-main)
    export IMMICH_QUALITY_APPROVED=1
    # This suite is for the generated main app with the live-login gate closed.
    grep -Fxq 'const LIVE_CONNECTIONS_ENABLED = false;' "$root/src/ImmichApp.tsx" || {
      echo "Hosted suite requires the locked offline main app." >&2; exit 1
    }
    echo "Hosted offline suite: ${scenarios[*]}"
    ;;
  *) echo "Invalid hosted suite option." >&2; exit 1 ;;
esac
if [[ "${IMMICH_UI_SCENARIO:-}" == quality-main && "${IMMICH_QUALITY_APPROVED:-0}" != 1 ]]; then
  echo "Quality scenario requires explicit local preference-change approval." >&2; exit 1
fi
# The existing MemoryMonitor deliberately profiles emulator-5554 only.
case "${IMMICH_UI_SCENARIO:-}" in
  media-probe|video-memory) [[ "$serial" == emulator-5554 ]] || { echo "Memory monitor target mismatch" >&2; exit 1; } ;;
esac
candidate_preflight() {
  [[ "$(sysctl -n kern.memorystatus_vm_pressure_level)" == 1 ]] || return 1
  local listing state component=com.manantra.immichscopedminimalnet.main
  listing="$(vega exec vda devices)" || return 1
  [[ "$(printf '%s\n' "$listing" | awk 'NF && $0 !~ /^List of devices attached/ {print $1, $2}')" == "emulator-5554 device" ]] || return 1
  vega device info --device "$serial" | jq -e --arg serial "$serial" '.simulated == true and .profile == "tv" and .os == "vega" and .architecture == "aarch64" and .deviceName == $serial' >/dev/null || return 1
  vega device installed-apps --device "$serial" | grep -Fx "$component" >/dev/null || return 1
  state="$(vega exec vda -s "$serial" shell "vlcm list --app-id $component")" || return 1
  if ! printf '%s\n' "$state" | awk 'NF {if(++n!=1 || $1!="application" || $2!="type" || $3!="pid" || $4!="id" || $5!="state") bad=1} END{exit (n!=1 || bad)}'; then
    echo "Refusing running or unrecognized minimal-network candidate state; no automatic termination." >&2
    return 1
  fi
}
if [[ "$candidate" == 1 ]]; then
  candidate_preflight || exit 1
  echo "Minimal-network target: com.manantra.immichscopedminimalnet.main"
fi
export IMMICH_UI_DEVICE_SERIAL="$serial"
echo "Verified simulated Vega TV: $serial"
if [[ "${1:-}" == "--preflight-only" && $# == 1 ]]; then exit 0; fi
if [[ $# != 0 ]]; then echo "Usage: run-vvd-ui.sh [--preflight-only]" >&2; exit 1; fi
if [[ "$candidate" == 1 ]]; then
  # Stop before installing dependencies if the global test flag is absent.
  vega exec vda -s "$serial" shell "test -e /tmp/automation-toolkit.enable" || {
    echo "Automation toolkit must already be enabled for this candidate." >&2; exit 1;
  }
  # Exclusive local evidence directory and unused Appium port. Never use an
  # already-running server. Candidate screenshots must stay in the local tree.
  export IMMICH_UI_SCREENSHOTS="$root/.vega-local/minimal-ui-$(date -u +%Y%m%dT%H%M%SZ)-$$"
  [[ -d "$root/.vega-local" && ! -L "$root/.vega-local" ]] || exit 1
  (umask 077; mkdir "$IMMICH_UI_SCREENSHOTS")
  python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",4723)); s.close()' || exit 1
fi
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
if [[ "$candidate" == 1 ]]; then
  candidate_preflight || exit 1
  python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",4723)); s.close()' || exit 1
fi
appium --address 127.0.0.1 --port 4723 > "$scratch/appium.log" 2>&1 &
server_pid=$!
ready=0
for attempt in {1..30}; do
  if [[ "$candidate" == 1 ]]; then
    kill -0 "$server_pid" 2>/dev/null || break
    if ! lsof -a -p "$server_pid" -iTCP:4723 -sTCP:LISTEN -t | grep -Fxq "$server_pid"; then
      sleep 2
      continue
    fi
  fi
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
  if [[ "$candidate" == 1 ]]; then
    component=com.manantra.immichscopedminimalnet.main
    candidate_preflight || return 1
  fi
  if [[ "$hosted_ci" == 1 ]]; then
    require_ci_target "$serial" || return 1
  else
    vega device info --device "$serial" | jq -e '.simulated == true and .profile == "tv"' >/dev/null || return 1
  fi
  vega device installed-apps --device "$serial" | grep -Fx "$component" >/dev/null || return 1
  # Start a fresh component without clearing its stored preferences.
  running="$(vega device running-apps --device "$serial")" || return 1
  if printf '%s\n' "$running" | grep -Fxq "$component"; then
    [[ "$candidate" == 0 ]] || { echo "Candidate became active; refusing termination." >&2; return 1; }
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
  if [[ "$candidate" == 1 ]]; then
    candidate_preflight || return 1
    lsof -a -p "$server_pid" -iTCP:4723 -sTCP:LISTEN -t | grep -Fxq "$server_pid" || return 1
    # Appium toolkit flag is an existing development-only device mechanism.
    # Require it already enabled rather than modifying global device state.
    vega exec vda -s "$serial" shell "test -e /tmp/automation-toolkit.enable" || {
      echo "Automation toolkit must already be enabled for this candidate." >&2; return 1;
    }
  else
    vega exec vda -s "$serial" shell "touch /tmp/automation-toolkit.enable" || return 1
  fi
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
