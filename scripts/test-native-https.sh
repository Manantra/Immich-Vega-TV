#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
pkg-config --atleast-version=7.85.0 libcurl
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
# pkg-config output is intentionally split into compiler arguments.
c++ -std=c++17 -Wall -Wextra -Werror $(pkg-config --cflags libcurl) \
    native/transport/HttpsTransport.cpp tests/native-https-runner.cpp \
    $(pkg-config --libs libcurl) -pthread -o "$scratch/native-https-runner"
python3 tests/test_native_https.py "$scratch/native-https-runner"
