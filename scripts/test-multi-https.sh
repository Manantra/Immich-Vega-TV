#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
python3 scripts/stage-multi-https.py --host-output "$scratch/candidate"
if [[ $# == 0 ]]; then
    pkg-config --atleast-version=7.85.0 libcurl
    # Compiler arguments from pkg-config intentionally split by shell.
    cflags=($(pkg-config --cflags libcurl))
    libs=($(pkg-config --libs libcurl))
elif [[ $# == 3 ]]; then
    prefix="$1"
    cares="$2"
    ssl="$3"
    test -f "$prefix/lib/libcurl.a"
    test -f "$cares/lib/libcares.a"
    export PKG_CONFIG_PATH=
    export PKG_CONFIG_LIBDIR="$prefix/lib/pkgconfig:$cares/lib/pkgconfig:$ssl/lib/pkgconfig"
    test "$(pkg-config --modversion libcurl)" = 8.23.0
    test "$(pkg-config --modversion libcares)" = 1.34.9
    extra=$(pkg-config --static --libs-only-l libcurl | sed -E 's/-lcurl([[:space:]]|$)//g;s/-lcares([[:space:]]|$)//g')
    cflags=(-I"$prefix/include" -DCURL_STATICLIB -DIMMICH_TRANSPORT_NO_PROXY_NETRC=1)
    libs=("$prefix/lib/libcurl.a" "$cares/lib/libcares.a" -L"$ssl/lib" $extra -lresolv)
else
    echo "Usage: $0 [pinned-curl-prefix pinned-cares-prefix openssl-prefix]" >&2
    exit 2
fi
build_runner() {
    c++ -std=c++17 -Wall -Wextra -Werror -Inative/transport "${cflags[@]}" \
        "$scratch/candidate/HttpsTransport.cpp" "$1" \
        "${libs[@]}" -pthread -o "$2"
}
build_runner tests/native-https-runner.cpp "$scratch/native-https-runner"
python3 tests/test_native_https.py "$scratch/native-https-runner"
build_runner tests/managed-worker-test.cpp "$scratch/worker-test"
python3 tests/test_managed_worker_https.py "$scratch/worker-test"
# The session candidate uses the same policy implementation and transfer driver.
c++ -std=c++17 -Wall -Wextra -Werror -Inative/transport -Inative/transport/session \
    "${cflags[@]}" $(pkg-config --cflags openssl) \
    "$scratch/candidate/HttpsTransport.cpp" native/transport/session/Session.cpp \
    tests/cares-vega/managed-session-test.cpp "${libs[@]}" $(pkg-config --libs openssl) \
    -pthread -o "$scratch/managed-session-test"
python3 - "$scratch/managed-session-test" <<'PYTEST'
import subprocess
import sys
subprocess.run([sys.argv[1]],check=True,timeout=20)
PYTEST
python3 tests/test_managed_worker_https.py "$scratch/managed-session-test" --session
