#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
c++ -std=c++17 -Wall -Wextra -Werror $(pkg-config --cflags openssl) tests/cares-vega/gallery-private-page-test.cpp $(pkg-config --libs openssl) -o "$scratch/test"
python3 -c 'import subprocess,sys;subprocess.run([sys.argv[1]],check=True,timeout=10)' "$scratch/test"
