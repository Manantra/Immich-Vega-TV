#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
c++ -std=c++17 -Wall -Wextra -Werror -Inative/transport -Inative/transport/session $(pkg-config --cflags libcurl openssl) \
  native/transport/session/Session.cpp tests/cares-vega/split-image-session-test.cpp \
  $(pkg-config --libs libcurl openssl) -pthread -o "$scratch/test"
"$scratch/test"
