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
# For a freshly started disposable VVD, bind the documented emulator alias
# to its VDA transport ID, not to the unrelated device serial number (DSN).
# Both selectors must report online; the targeted Vega CLI must independently
# identify a simulated x86_64 Vega TV with the same alias.
ci_vvd_target() {
  local listing target serial transport info state
  listing="$(timeout 15 vega exec vda devices -l)" || {
    echo "VVD admission: VDA enumeration failed." >&2; return 1;
  }
  target="$(printf '%s\n' "$listing" | tr -d '\r' | awk '
    NF && $0 !~ /^List of devices attached/ {
      n++; alias=$1; online=($2=="device");
      for(i=3;i<=NF;i++) if($i ~ /^transport_id:[0-9]+$/) {t++; id=substr($i,14)}
    }
    END {if(n==1 && online && t==1 && alias!="" && id!="") print alias " " id; else exit 1}
  ')" || {
    echo "VVD admission: expected one online VDA device with one transport ID." >&2; return 1;
  }
  read -r serial transport <<< "$target"
  [[ "$serial" =~ ^emulator-[0-9]+$ && "$transport" =~ ^[1-9][0-9]{0,9}$ ]] || {
    echo "VVD admission: invalid emulator alias or transport ID." >&2; return 1;
  }
  if [[ -n "${IMMICH_CI_TRANSPORT_ID:-}" && "$transport" != "$IMMICH_CI_TRANSPORT_ID" ]]; then
    echo "VVD admission: recorded transport ID changed." >&2; return 1
  fi
  state="$(timeout 15 vega exec vda -s "$serial" get-state)" || {
    echo "VVD admission: alias state query failed." >&2; return 1;
  }
  [[ "${state%$'\r'}" == device ]] || {
    echo "VVD admission: alias is not online." >&2; return 1;
  }
  state="$(timeout 15 vega exec vda -t "$transport" get-state)" || {
    echo "VVD admission: transport state query failed." >&2; return 1;
  }
  [[ "${state%$'\r'}" == device ]] || {
    echo "VVD admission: transport is not online." >&2; return 1;
  }
  info="$(timeout 15 vega device info --device "$serial")" || {
    echo "VVD admission: device info query failed." >&2; return 1;
  }
  local rejected
  rejected="$(printf '%s\n' "$info" | jq -ers --arg serial "$serial" '
    if length != 1 or (.[0] | type) != "object" then error("Expected one object") else
    .[0] |
    [if .simulated != true then "simulated" else empty end,
     if .profile != "tv" then "profile" else empty end,
     if .os != "vega" then "os" else empty end,
     if .architecture != "x86_64" then "architecture" else empty end,
     if .deviceName != $serial then "deviceName" else empty end] | join(",")
    end' 2>/dev/null)" || {
    echo "VVD admission: device info is not valid JSON." >&2; return 1;
  }
  [[ -z "$rejected" ]] || {
    echo "VVD admission: identity checks failed: $rejected." >&2; return 1;
  }
  # Confirm the complete alias/transport mapping again after the queries.
  local after
  after="$(timeout 15 vega exec vda devices -l)" || return 1
  [[ "$(printf '%s\n' "$listing" | tr -d '\r')" == "$(printf '%s\n' "$after" | tr -d '\r')" ]] || {
    echo "VVD admission: device inventory changed during verification." >&2; return 1;
  }
  printf '%s %s\n' "$serial" "$transport"
}
require_ci_target() {
  local expected="$1" actual
  [[ -n "$expected" && "${IMMICH_CI_TRANSPORT_ID:-}" =~ ^[1-9][0-9]{0,9}$ ]] || {
    echo "VVD admission: no recorded alias/transport target." >&2; return 1;
  }
  actual="$(ci_vvd_target)" || return 1
  [[ "$actual" == "$expected $IMMICH_CI_TRANSPORT_ID" ]] || {
    echo "VVD admission: selected target changed." >&2; return 1;
  }
}
ci_filtered_logs() {
  # Only synthetic CI data. Keyword filtering is not general secret detection.
  grep -Eiv 'api.?key|authorization|bearer|password|access.?token|refresh.?token|cookie|secret' | tail -n 120 || true
}

# VPT validates the manifest for every package, but only runs its native ABI
# validator if the package contains native code. Do not equate absence of the
# native success marker with failure on a pure JavaScript development package.
# Native candidates must still pass the default (strict) VPT ABI check.
ci_validate_package() {
  local package="$1" evidence="$2"
  timeout 45 vega exec vpt validate "$package" > "$evidence/validation" 2>&1 || {
    echo "PACKAGE FAILURE: VPT validation failed." >&2; return 1;
  }
  if ! grep -Fxq 'manifest validation found 0 errors' "$evidence/validation" ||
     grep -Eiq 'dlopen usage|ABI validation failed' "$evidence/validation"; then
    echo "PACKAGE FAILURE: manifest or ABI validation rejected." >&2; return 1
  fi
  timeout 30 vega exec vpt show-contents "$package" > "$evidence/contents" || {
    echo "PACKAGE FAILURE: cannot inspect package contents." >&2; return 1;
  }
  if ! grep -Fxq 'manifest.toml' "$evidence/contents"; then
    echo "PACKAGE FAILURE: missing packaged manifest." >&2; return 1
  fi
  if grep -Eq '^lib/|[.]so([.]|$)|[.]a$' "$evidence/contents" ||
     grep -Fq 'starting ABI validation' "$evidence/validation"; then
    grep -Fxq 'ABI validation passed!' "$evidence/validation" || {
      echo "PACKAGE FAILURE: native ABI success marker missing." >&2; return 1;
    }
    echo "PASS: VPT manifest and native ABI validation."
  else
    echo "PASS: VPT manifest validation; no packaged native libraries."
  fi
}
