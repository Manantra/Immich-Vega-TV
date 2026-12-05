#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Control experiment: unmodified Amazon helloWorld, same package ID and SDK.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target="$root/.vega-local/ImmichVegaTV"
[[ ! -e "$target" ]] || { echo "Refusing to overwrite generated project" >&2; exit 1; }
mkdir -p "$(dirname "$target")"
vega project generate --template helloWorld --name ImmichVegaTV --packageId com.manantra.immichvegatv --outputDir "$target"
cd "$target"
vega project update-manifest --os-min 2.0 --os-version 2.0
vega project install --fix
npm install --no-audit --no-fund
vega project doctor
npm run build:app
test -s build/x86_64-release/immichvegatv_x86_64.vpkg
