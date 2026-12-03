#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Run only against the disposable offline test device after strict liveness.
set -euo pipefail
if [[ "${IMMICH_UI_SCENARIO:-}" == scoped-navigation && "${IMMICH_SCOPED_NAV_APPROVED:-}" != 1 ]]; then
  echo "Scoped navigation requires the approved test runner" >&2
  exit 1
fi
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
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
# Fail early if another development package displaced the intended app.
component=com.manantra.immichvegatv.main
if [[ "${IMMICH_UI_SCENARIO:-}" == media-probe ]]; then
  component=com.manantra.immichvegatv.mediaprobe.main
elif [[ "${IMMICH_UI_SCENARIO:-}" == quality-probe || "${IMMICH_UI_SCENARIO:-}" == scoped-navigation ]]; then
  component=com.manantra.immichvegatv.netprobe.main
fi
vega device info | jq -e '.simulated == true and .profile == "tv"' >/dev/null
vega device installed-apps | grep -Fx "$component" >/dev/null
# Start a fresh component without clearing its stored language or interval.
if vega device running-apps | grep -Fx "$component" >/dev/null; then
  vega device terminate-app --appName "$component"
fi
vega exec vda shell "touch /tmp/automation-toolkit.enable"
limit=180
if [[ "${IMMICH_UI_SCENARIO:-}" == video-memory ]]; then limit=300; fi
if ! timeout "$limit" "$scratch/python/bin/python" -u "$root/tests/vvd-offline-ui-v2.py"; then
  echo "Offline UI scenario failed; last Appium diagnostics:" >&2
  grep -Eiv 'authorization|bearer|password|api.?key|access.?token|refresh.?token|cookie|secret' "$scratch/appium.log" | tail -n 80 || true
  exit 1
fi
echo "PASS: offline UI smoke scenario completed."
