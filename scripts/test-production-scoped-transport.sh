#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
c++ -std=c++17 -Wall -Wextra -Werror -Inative/transport -Inative/transport/session -Inative/transport/scoped -Itests/cares-vega $(pkg-config --cflags libcurl openssl) \
  native/transport/session/Session.cpp native/transport/HttpsTransport.cpp tests/cares-vega/production-scoped-transport-test.cpp \
  $(pkg-config --libs libcurl openssl) -pthread -o "$scratch/test"
python3 -c 'import subprocess,sys;subprocess.run([sys.argv[1]],check=True,timeout=15)' "$scratch/test"
