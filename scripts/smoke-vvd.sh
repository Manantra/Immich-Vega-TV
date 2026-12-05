#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Run only in explicitly admitted disposable GitHub-hosted CI.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$root/scripts/vvd-ci-target.sh"
require_disposable_ci || exit 1
vpkg="${1:?Usage: bash scripts/smoke-vvd.sh PATH.vpkg COMPONENT_ID}"
component="${2:?Provide the exact interactive component ID from manifest.toml}"
[[ "$#" == 2 && -s "$vpkg" && "$vpkg" == *_x86_64.vpkg ]] || { echo "Expected nonempty x86_64 VPKG." >&2; exit 1; }
[[ "$component" =~ ^com\.manantra\.immichvegatv\.[A-Za-z0-9._-]+$ ]] || { echo "Unexpected component ID; inspect manifest.toml." >&2; exit 1; }
command -v vega >/dev/null || exit 1
# Require a fresh job, not an already running developer device.
listing="$(timeout 15 vega exec vda devices)" || exit 1
if printf '%s\n' "$listing" | awk 'NF && $0 !~ /^List of devices attached/ {found=1} END {exit !found}'; then
  echo "Refusing pre-existing VDA devices." >&2; exit 1
fi
# Validate actual package identity before starting the disposable guest.
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
ci_validate_package "$vpkg" "$scratch" || exit 1
timeout 30 vega exec vpt dump "$vpkg" manifest.toml --dest-path "$scratch/manifest.toml" || exit 1
[[ "$(python3 "$root/scripts/main-component.py" "$scratch/manifest.toml")" == "$component" ]] || { echo "Package component mismatch." >&2; exit 1; }
if [[ "${VVD_HEADLESS:-0}" == 1 ]]; then
  vega virtual-device start --no-gui || exit 2
else
  vega virtual-device start || exit 2
fi
# Admit one verified simulated x86_64 TV, require three consecutive checks.
ready=0
serial=""
transport=""
for attempt in {1..12}; do
  echo "VVD readiness attempt $attempt/12."
  if ! candidate_target="$(ci_vvd_target)"; then
    ready=0
  elif [[ -n "$serial" && "$candidate_target" != "$serial $transport" ]]; then
    echo "INFRASTRUCTURE FAILURE: verified device changed during readiness." >&2
    exit 2
  else
    # Lock the first fully verified identity, even if its shell is not yet ready.
    read -r serial transport <<< "$candidate_target"
    if timeout 10 vega exec vda -s "$serial" shell echo IMMICH_VVD_READY | tr -d '\r' | grep -Fxq IMMICH_VVD_READY; then
      ready=$((ready+1))
      echo "VVD shell readiness: $ready/3."
      [[ "$ready" -lt 3 ]] || break
    else
      echo "VVD readiness: verified device shell did not respond." >&2
      ready=0
    fi
  fi
  sleep 5
done
if [[ "$ready" -lt 3 ]]; then
  echo "INFRASTRUCTURE FAILURE: verified VDA transport did not remain ready." >&2
  exit 2
fi
export IMMICH_CI_TRANSPORT_ID="$transport"
printf 'IMMICH_CI_DEVICE_SERIAL=%s\nIMMICH_UI_DEVICE_SERIAL=%s\nIMMICH_CI_TRANSPORT_ID=%s\n' "$serial" "$serial" "$transport" >> "$GITHUB_ENV" || exit 1
# Retry only explicit transport failures during installation, never a runtime crash.
for attempt in 1 2 3; do
  require_ci_target "$serial" || exit 2
  if output="$(timeout 60 vega device install-app -p "$vpkg" --device "$serial" 2>&1)"; then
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
  require_ci_target "$serial" || exit 2
done
# Begin package-filtered log capture after install and before launch.
# Only synthetic data is used in CI; never upload unfiltered logs.
log="$scratch/app.log"
timeout 90 vega exec vda -s "$serial" shell loggingctl log -v com.manantra.immichvegatv -f > "$log" 2>&1 &
logpid=$!
finish_log() {
  kill "$logpid" 2>/dev/null || true
  wait "$logpid" 2>/dev/null || true
  echo "Early application logs:"
  ci_filtered_logs < "$log"
  rm -rf "$scratch"
}
trap finish_log EXIT
sleep 2
require_ci_target "$serial" || exit 2
if ! timeout 30 vega device launch-app --device "$serial" --appName "$component"; then
  echo "LAUNCH FAILURE" >&2
  exit 3
fi
# CLI may report "not running" with exit code zero. Require exact membership
# in the running-app list at multiple checkpoints.
diagnostics() {
  echo "Capturing application-filtered device logs" >&2
  require_ci_target "$serial" || return 1
  timeout 30 vega exec vda -s "$serial" shell loggingctl log -v com.manantra.immichvegatv | ci_filtered_logs || true
}
for delay in 2 6 15; do
  sleep "$delay"
  require_ci_target "$serial" || exit 2
  if ! running="$(vega device running-apps --device "$serial")"; then
    diagnostics
    exit 1
  fi
  printf '%s\n' "$running"
  if ! printf '%s\n' "$running" | tr -d '\r' | grep -Fxq "$component"; then
    echo "RUNTIME FAILURE: $component is absent from the running-app list" >&2
    vega device is-app-running --device "$serial" --appName "$component" || true
    diagnostics
    exit 1
  fi
done
echo "PASS: app process remained running at all three checkpoints."
echo "Check the visible app and the offline smoke-test checklist in docs/VEGA_SETUP.md."
