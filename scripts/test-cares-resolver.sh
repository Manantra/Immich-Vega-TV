#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
prefix="${1:?Provide the isolated c-ares 1.34.9 static build prefix}"
test -f "$prefix/lib/libcares.a"
test -f "$prefix/lib/pkgconfig/libcares.pc"
export PKG_CONFIG_PATH=
export PKG_CONFIG_LIBDIR="$prefix/lib/pkgconfig"
test "$(pkg-config --modversion libcares)" = "1.34.9"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
c++ -std=c++17 -Wall -Wextra -Werror $(pkg-config --static --cflags libcares) \
  tests/cares-resolver-probe.cpp "$prefix/lib/libcares.a" \
  $(pkg-config --static --libs-only-other libcares) $(pkg-config --static --libs-only-l libcares | sed 's/-lcares//') \
  -pthread -o "$scratch/cares-probe"
python3 tests/test_cares_resolver_probe.py "$scratch/cares-probe"
