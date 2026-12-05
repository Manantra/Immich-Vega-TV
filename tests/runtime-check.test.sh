#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
printf '%s\n' '{"bundles":["index.amzn__react-native-kepler-4.hermes.bundle"]}' > "$scratch/modern.json"
printf '%s\n' '{"bundles":["index.amzn__react-native-kepler-4.hermes.bundle","index.amzn__react-native-kepler-2.hermes.bundle"]}' > "$scratch/mixed.json"
node "$root/scripts/check-runtime.cjs" bundle "$scratch/modern.json"
if node "$root/scripts/check-runtime.cjs" bundle "$scratch/mixed.json"; then
  echo 'Expected mixed runtime to fail' >&2; exit 1
fi
printf '%s\n' '{"packages":{"node_modules/@amazon-devices/react-native-kepler":{"version":"4.0.0"},"node_modules/legacy/node_modules/@amazon-devices/react-native-kepler":{"version":"2.0.0"}}}' > "$scratch/lock.json"
if node "$root/scripts/check-runtime.cjs" lock "$scratch/lock.json"; then
  echo 'Expected nested legacy runtime to fail' >&2; exit 1
fi
echo 'Runtime audit regression checks passed.'
