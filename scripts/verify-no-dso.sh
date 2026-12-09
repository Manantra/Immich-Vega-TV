#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Inspect ELF imports using llvm-nm from the selected official Vega SDK.
set -euo pipefail
project="$(cd "${1:?Usage: verify-no-dso.sh GENERATED_MODULE_DIR LLVM_NM MODULE_NAME}" && pwd)"
nm="${2:?Supply the absolute SDK llvm-nm path}"
module="${3:?Supply the generated module name}"
[[ -x "$nm" && "$module" =~ ^[A-Za-z0-9_]+$ ]] || exit 1
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
for arch in aarch64 armv7 x86_64; do
  library="$project/build/$arch-release/lib/lib$module.so"
  [[ -s "$library" ]] || { echo "Missing $arch library" >&2; exit 1; }
  "$nm" --dynamic --undefined-only "$library" > "$scratch/imports"
  [[ -s "$scratch/imports" ]] || { echo "No import data for $arch" >&2; exit 1; }
  if grep -E '[[:space:]](dlopen|dlmopen|dlsym|dlvsym|dlclose|dlerror)(@|$)' "$scratch/imports"; then
    echo "$arch: unexpected dynamic loader import" >&2
    exit 1
  fi
  # dladdr queries an already loaded address; SDK libunwind uses it.
  # Report it separately, without changing SDK libraries.
  if grep -E '[[:space:]](dladdr|dladdr1)(@|$)' "$scratch/imports"; then
    echo "$arch: address introspection import present"
  fi
  echo "$arch: no dynamic loading imports"
done
