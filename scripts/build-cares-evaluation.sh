#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Isolated host experiment, not a production dependency installer.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
archive="${1:?Provide the official c-ares-1.34.9.tar.gz}"
output="${2:?Provide a new subdirectory under .vega-local}"
# Verify the published release digest before extracting or executing build scripts.
paths=$(python3 - "$archive" "$output" <<'PY'
import hashlib
from pathlib import Path
import sys
archive = Path(sys.argv[1]).resolve(strict=True)
output = Path(sys.argv[2]).resolve()
root = Path(".vega-local").resolve()
if output == root or not output.is_relative_to(root) or output.exists():
    raise SystemExit("Require a fresh evaluation directory below .vega-local")
if "\n" in str(archive) or "\n" in str(output):
    raise SystemExit("Unsupported path")
with archive.open("rb") as stream:
    digest = hashlib.file_digest(stream, "sha256").hexdigest()
if digest != "9364b70a12eb59a06830fb488d9357f90100dff0d98b23ea3593a183d43e6f2f":
    raise SystemExit("Unexpected c-ares archive digest")
print(archive)
print(output)
PY
)
archive=$(printf '%s\n' "$paths" | sed -n '1p')
output=$(printf '%s\n' "$paths" | sed -n '2p')
mkdir -p "$(dirname "$output")"
mkdir "$output"
tar -xf "$archive" -C "$output"
cmake -S "$output/c-ares-1.34.9" -B "$output/build" \
  -DCARES_STATIC=ON -DCARES_SHARED=OFF -DCARES_BUILD_TOOLS=OFF \
  -DCARES_BUILD_TESTS=OFF -DCARES_STATIC_PIC=ON -DCARES_THREADS=ON \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$output/prefix"
cmake --build "$output/build" --parallel 4
cmake --install "$output/build"
bash scripts/test-cares-resolver.sh "$output/prefix"
