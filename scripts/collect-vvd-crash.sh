#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Only run in the disposable offline-demo CI device. Raw reports are not uploaded.
set -euo pipefail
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
  strings -n 8 "$scratch/report-$idx.acr" | grep -Ei 'SIGABRT|SIGSEGV|abort message|fatal|exception|assertion|backtrace|libhermes|libreact|libEGL|libGL|w3cmedia|async.?storage|keplerscript|failed to load|cannot find|cannot open' | cut -c1-500 | head -n 80 || true
done < "$scratch/ids"
