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
# Allow startup to settle before the running-app probe. This is not a UI test.
sleep 8
vega device is-app-running --device VirtualDevice --appName "$component"
vega device running-apps --device VirtualDevice
echo "Check the visible app and the offline smoke-test checklist in docs/VEGA_SETUP.md."
