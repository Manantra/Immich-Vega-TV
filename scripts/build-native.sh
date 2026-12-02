#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target="$root/.vega-local/ImmichVegaTV"
vega --version
bash "$root/scripts/prepare-vega.sh"
cd "$target"
# Let Vega validate the package versions for the targeted OS.
vega project install --fix
npm install --no-audit --no-fund
vega project doctor
node "$root/scripts/check-runtime.cjs" lock package-lock.json
npm run build:app
# A green pipeline must contain actual packages, not just compiled JS.
if [[ ! -d build ]] || ! find build -type f -name '*.vpkg' -size +0c -print -quit | grep -q .; then
  echo "No nonempty VPKG was generated." >&2
  exit 1
fi
find build -type f -name '*.vpkg' -size +0c -print
