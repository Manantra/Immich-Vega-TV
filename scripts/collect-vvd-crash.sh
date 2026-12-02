#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Only run in the disposable offline-demo CI device. Raw reports are not uploaded.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
timeout 30 vega exec vda shell loggingctl vault --ls SYSTEM_TOMBSTONE/acr > "$scratch/index.json"
cat "$scratch/index.json"
python3 - "$scratch/index.json" <<'PY' > "$scratch/ids"
import json, re, sys
with open(sys.argv[1]) as f:
    data = json.load(f)
for item in data.get("artifacts", []):
    match = re.fullmatch(r"(\d+)#crash_\d+_\d+_\d+_\d+_\d+_com_manantra_immichvegatv\.acr", item)
    if match:
        print(match[1])
PY
while IFS= read -r idx; do
  [[ "$idx" =~ ^[0-9]+$ ]] || exit 1
  timeout 30 vega exec vda shell loggingctl vault --cat SYSTEM_TOMBSTONE "$idx" > "$scratch/report-$idx.acr" || continue
  echo "App crash report $idx: $(wc -c < "$scratch/report-$idx.acr") bytes."
  # ACR may be binary. Print only bounded diagnostic strings, never raw report.
  python3 "$root/scripts/summarize-crash.py" "$scratch/report-$idx.acr"
done < "$scratch/ids"
