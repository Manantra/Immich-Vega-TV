#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Shared admission for the disposable GitHub-hosted x86_64 VVD jobs.
# This is an accidental-use guard, not a security boundary against a hostile host.
require_disposable_ci() {
  [[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted &&
     "${IMMICH_DISPOSABLE_CI:-}" == 1 && -n "${GITHUB_ENV:-}" ]] || {
    echo "Only explicitly approved disposable GitHub-hosted offline CI is supported." >&2
    return 1
  }
}
ci_vvd_serial() {
  local listing serial
  listing="$(timeout 15 vega exec vda devices)" || return 1
  serial="$(printf '%s\n' "$listing" | awk 'NF && $0 !~ /^List of devices attached/ {n++; if(NF==2 && $2=="device") s=$1} END {if(n==1 && s!="") print s; else exit 1}')" || return 1
  [[ "$serial" =~ ^[A-Za-z0-9._:-]+$ ]] || return 1
  [[ "$(timeout 15 vega exec vda -s "$serial" get-serialno)" == "$serial" ]] || return 1
  timeout 15 vega device info --device "$serial" | jq -e --arg serial "$serial" '.simulated == true and .profile == "tv" and .os == "vega" and .architecture == "x86_64" and .deviceName == $serial' >/dev/null || return 1
  printf '%s\n' "$serial"
}
require_ci_target() {
  local expected="$1"
  [[ -n "$expected" && "$(ci_vvd_serial)" == "$expected" ]]
}
ci_filtered_logs() {
  # Only synthetic CI data. Keyword filtering is not general secret detection.
  grep -Eiv 'api.?key|authorization|bearer|password|access.?token|refresh.?token|cookie|secret' | tail -n 120 || true
}
