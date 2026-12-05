#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
prefix="${1:?Provide pinned isolated libcurl 8.23.0 host install prefix}"
cares="${2:?Provide pinned isolated c-ares 1.34.9 host install prefix}"
ssl="${3:?Provide local OpenSSL host install prefix}"
test -f "$prefix/lib/libcurl.a"
test -f "$cares/lib/libcares.a"
test -f "$ssl/lib/libssl.dylib" || test -f "$ssl/lib/libssl.so" || test -f "$ssl/lib/libssl.a"
export PKG_CONFIG_PATH=
export PKG_CONFIG_LIBDIR="$prefix/lib/pkgconfig:$cares/lib/pkgconfig:$ssl/lib/pkgconfig"
test "$(pkg-config --modversion libcurl)" = 8.23.0
test "$(pkg-config --modversion libcares)" = 1.34.9
extra=$(pkg-config --static --libs-only-l libcurl | sed -E "s/-lcurl([[:space:]]|$)//g;s/-lcares([[:space:]]|$)//g")
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
c++ -std=c++17 -Wall -Wextra -Werror -I"$prefix/include" -DCURL_STATICLIB \
  -DIMMICH_TRANSPORT_NO_PROXY_NETRC=1 tests/cares-vega/curl-dns-host-runner.cpp \
  "$prefix/lib/libcurl.a" "$cares/lib/libcares.a" -L"$ssl/lib" $extra -lresolv -pthread -o "$scratch/probe"
c++ -std=c++17 -Wall -Wextra -Werror -Inative/transport -I"$prefix/include" -DCURL_STATICLIB \
  -DIMMICH_TRANSPORT_NO_PROXY_NETRC=1 tests/cares-vega/managed-dns-host-runner.cpp \
  "$prefix/lib/libcurl.a" "$cares/lib/libcares.a" -L"$ssl/lib" $extra -lresolv -pthread -o "$scratch/managed-probe"
python3 - "$scratch/probe" "$scratch/managed-probe" <<'PY'
import subprocess
import sys
subprocess.run([sys.argv[1], "baseline"], check=True, timeout=15)
subprocess.run([sys.argv[1]], check=True, timeout=30)
subprocess.run([sys.argv[2]], check=True, timeout=30)
PY
