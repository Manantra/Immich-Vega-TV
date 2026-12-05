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
