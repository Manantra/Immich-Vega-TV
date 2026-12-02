#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Run only on a developer machine with the official Vega Virtual Device installed.
set -euo pipefail
vpkg="${1:?Usage: bash scripts/smoke-vvd.sh PATH.vpkg COMPONENT_ID}"
component="${2:?Provide the exact interactive component ID from manifest.toml}"
[[ -s "$vpkg" && "$vpkg" == *.vpkg ]] || { echo "Missing or empty VPKG." >&2; exit 1; }
[[ "$component" =~ ^com\.manantra\.immichvegatv\.[A-Za-z0-9._-]+$ ]] || { echo "Unexpected component ID; inspect manifest.toml." >&2; exit 1; }
command -v vega >/dev/null || { echo "Install the Vega SDK and Virtual Device first." >&2; exit 1; }
if [[ "${VVD_HEADLESS:-0}" == 1 ]]; then
  vega virtual-device start --no-gui
else
  vega virtual-device start
fi
vega device list
vega run-app "$vpkg" "$component" -d VirtualDevice
# CLI may report "not running" with exit code zero. Require exact membership
# in the running-app list at multiple checkpoints.
diagnostics() {
  echo "Capturing application-filtered device logs" >&2
  timeout 30 vega exec vda shell loggingctl log -v com.manantra.immichvegatv || true
  timeout 30 vega exec vda shell loggingctl vault --ls SYSTEM_TOMBSTONE/acr || true
  timeout 30 vega exec vda shell loggingctl log -p err | tail -n 150 || true
}
for delay in 2 6 15; do
  sleep "$delay"
  if ! running="$(vega device running-apps --device VirtualDevice)"; then
    diagnostics
    exit 1
  fi
  printf '%s\n' "$running"
  if ! printf '%s\n' "$running" | tr -d '\r' | grep -Fxq "$component"; then
    echo "FAIL: $component is absent from the running-app list" >&2
    vega device is-app-running --device VirtualDevice --appName "$component" || true
    diagnostics
    exit 1
  fi
done
echo "PASS: app process remained running at all three checkpoints."
echo "Check the visible app and the offline smoke-test checklist in docs/VEGA_SETUP.md."
