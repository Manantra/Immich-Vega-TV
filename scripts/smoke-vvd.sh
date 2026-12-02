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
# Allow guest services and VDA transport to settle, not just the initial boot.
ready=0
for attempt in {1..12}; do
  if timeout 15 vega exec vda wait-for-device &&
     timeout 10 vega exec vda shell echo IMMICH_VVD_READY | tr -d '\r' | grep -Fxq IMMICH_VVD_READY; then
    ready=$((ready+1))
    [[ "$ready" -lt 3 ]] || break
  else
    ready=0
  fi
  sleep 5
done
if [[ "$ready" -lt 3 ]]; then
  echo "INFRASTRUCTURE FAILURE: VDA transport did not remain ready." >&2
  exit 2
fi
# Retry only explicit transport failures during installation, never a runtime crash.
for attempt in 1 2 3; do
  if output="$(timeout 60 vega device install-app -p "$vpkg" --device VirtualDevice 2>&1)"; then
    printf '%s\n' "$output"
    break
  fi
  printf '%s\n' "$output" >&2
  if ! grep -Eiq 'device offline|transport offline|error: closed' <<<"$output"; then
    echo "INSTALL FAILURE: non-transport error" >&2
    exit 3
  fi
  if [[ "$attempt" == 3 ]]; then
    echo "INFRASTRUCTURE FAILURE: repeated transport loss during installation" >&2
    exit 2
  fi
  sleep 10
  timeout 30 vega exec vda wait-for-device || exit 2
done
# Begin package-filtered log capture after install and before launch.
# Only synthetic data is used in CI; never upload unfiltered logs.
log="$(mktemp)"
timeout 90 vega exec vda shell loggingctl log -v com.manantra.immichvegatv -f > "$log" 2>&1 &
logpid=$!
finish_log() {
  kill "$logpid" 2>/dev/null || true
  wait "$logpid" 2>/dev/null || true
  echo "Early application logs:"
  grep -Eiv 'api.?key|authorization|bearer|password|access.?token|refresh.?token|cookie|secret' "$log" | tail -n 120 || true
  rm -f "$log"
}
trap finish_log EXIT
sleep 2
if ! timeout 30 vega device launch-app --device VirtualDevice --appName "$component"; then
  echo "LAUNCH FAILURE" >&2
  exit 3
fi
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
    echo "RUNTIME FAILURE: $component is absent from the running-app list" >&2
    vega device is-app-running --device VirtualDevice --appName "$component" || true
    diagnostics
    exit 1
  fi
done
echo "PASS: app process remained running at all three checkpoints."
echo "Check the visible app and the offline smoke-test checklist in docs/VEGA_SETUP.md."
