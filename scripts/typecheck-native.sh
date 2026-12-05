#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Type-check with the generated project's actual SDK dependencies, not mocks.
set -euo pipefail
project="$(realpath "${1:?Usage: bash scripts/typecheck-native.sh GENERATED_PROJECT}")"
cd "$project"
test -x node_modules/.bin/tsc || { echo "Generated project does not include TypeScript." >&2; exit 1; }
test -f tsconfig.json || { echo "Generated project has no tsconfig.json." >&2; exit 1; }
config="$(mktemp "$project/tsconfig.immich.XXXXXX.json")"
trap 'rm -f "$config"' EXIT
cat > "$config" <<'JSON'
{
  "extends": "./tsconfig.json",
  "compilerOptions": {"noEmit": true, "skipLibCheck": true},
  "include": ["immich-app/**/*.ts", "immich-app/**/*.tsx"],
  "exclude": ["node_modules", "build"]
}
JSON
node_modules/.bin/tsc --project "$config" --pretty false
