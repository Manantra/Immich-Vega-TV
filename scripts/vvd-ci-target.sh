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
  local listing serial reported info
  listing="$(timeout 15 vega exec vda devices)" || {
    echo "VVD admission: VDA enumeration failed." >&2; return 1;
  }
  serial="$(printf '%s\n' "$listing" | tr -d '\r' | awk 'NF && $0 !~ /^List of devices attached/ {n++; if(NF==2 && $2=="device") s=$1} END {if(n==1 && s!="") print s; else exit 1}')" || {
    echo "VVD admission: expected exactly one online VDA device." >&2; return 1;
  }
  [[ "$serial" =~ ^emulator-[0-9]+$ ]] || {
    echo "VVD admission: expected a virtual-device transport alias." >&2; return 1;
  }
  reported="$(timeout 15 vega exec vda -s "$serial" get-serialno)" || {
    echo "VVD admission: serial query failed." >&2; return 1;
  }
  # Accept one CR from a CRLF terminator, not arbitrary whitespace or
  # additional output lines. The reported DSN can differ from a VDA alias.
  reported="${reported%$'\r'}"
  [[ "$reported" == "$serial" || "$reported" =~ ^[A-Za-z0-9]{8,64}$ ]] || {
    echo "VVD admission: VDA serial mismatch (unexpected format)." >&2; return 1;
  }
  info="$(timeout 15 vega device info --device "$serial")" || {
    echo "VVD admission: device info query failed." >&2; return 1;
  }
  # Report only the names of failed checks, never raw device info (which
  # includes identifiers and hostnames). Do not relax identity requirements.
  local rejected
  rejected="$(printf '%s\n' "$info" | jq -ers --arg serial "$serial" --arg reported "$reported" '
    if length != 1 or (.[0] | type) != "object" then error("Expected one object") else
    .[0] |
    [if .simulated != true then "simulated" else empty end,
     if .profile != "tv" then "profile" else empty end,
     if .os != "vega" then "os" else empty end,
     if .architecture != "x86_64" then "architecture" else empty end,
     if .deviceName != $serial then "deviceName" else empty end,
     if $reported != $serial and .idme != $reported then "DSN corroboration" else empty end] | join(",")
    end' 2>/dev/null)" || {
    echo "VVD admission: device info is not valid JSON." >&2; return 1;
  }
  [[ -z "$rejected" ]] || {
    echo "VVD admission: identity checks failed: $rejected." >&2; return 1;
  }
  if [[ "$reported" != "$serial" ]]; then
    echo "VVD admission: device DSN corroborated by CLI device info." >&2
  fi
  printf '%s\n' "$serial"
}
require_ci_target() {
  local expected="$1" actual
  [[ -n "$expected" ]] || { echo "VVD admission: no recorded target." >&2; return 1; }
  actual="$(ci_vvd_serial)" || return 1
  [[ "$actual" == "$expected" ]] || {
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
