#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
PYTHONDONTWRITEBYTECODE=1 python3 scripts/stage-multi-https.py --host-output "$scratch/worker"
if [[ $# == 0 ]]; then
    pkg-config --atleast-version=7.85.0 libcurl
    cflags=($(pkg-config --cflags libcurl openssl))
    libs=($(pkg-config --libs libcurl openssl))
elif [[ $# == 3 ]]; then
    prefix="$1"; cares="$2"; ssl="$3"
    test -f "$prefix/lib/libcurl.a"
    test -f "$cares/lib/libcares.a"
    export PKG_CONFIG_PATH=
    export PKG_CONFIG_LIBDIR="$prefix/lib/pkgconfig:$cares/lib/pkgconfig:$ssl/lib/pkgconfig"
    test "$(pkg-config --modversion libcurl)" = 8.23.0
    test "$(pkg-config --modversion libcares)" = 1.34.9
    extra=$(pkg-config --static --libs-only-l libcurl | sed -E 's/-lcurl([[:space:]]|$)//g;s/-lcares([[:space:]]|$)//g')
    cflags=(-I"$prefix/include" -DCURL_STATICLIB -DIMMICH_TRANSPORT_NO_PROXY_NETRC=1 $(pkg-config --cflags openssl))
    libs=("$prefix/lib/libcurl.a" "$cares/lib/libcares.a" -L"$ssl/lib" $extra $(pkg-config --libs openssl) -lresolv)
else
    echo "Usage: $0 [pinned-curl-prefix pinned-cares-prefix openssl-prefix]" >&2
    exit 2
fi
c++ -std=c++17 -Wall -Wextra -Werror -Inative/transport -Inative/transport/session -Inative/transport/scoped -Itests/cares-vega "${cflags[@]}" \
  native/transport/session/Session.cpp "$scratch/worker/HttpsTransport.cpp" tests/cares-vega/production-scoped-https-runner.cpp \
  "${libs[@]}" -pthread -o "$scratch/test"
PYTHONDONTWRITEBYTECODE=1 python3 tests/test_production_scoped_https.py "$scratch/test"
