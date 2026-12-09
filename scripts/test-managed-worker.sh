#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
c++ -std=c++17 -Wall -Wextra -Werror -Inative/transport $(pkg-config --cflags libcurl) \
  native/transport/HttpsTransport.cpp tests/managed-worker-test.cpp \
  $(pkg-config --libs libcurl) -pthread -o "$scratch/worker-test"
# Bound a failed concurrency test; no dependency on GNU timeout on macOS.
python3 - "$scratch/worker-test" <<'PY'
import subprocess
import sys
subprocess.run([sys.argv[1]], check=True, timeout=15)
PY
python3 tests/test_managed_worker_https.py "$scratch/worker-test"
