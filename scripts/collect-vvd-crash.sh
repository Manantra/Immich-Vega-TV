#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Only run in the disposable offline-demo CI device. Raw reports are not uploaded.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$root/scripts/vvd-ci-target.sh"
require_disposable_ci || exit 1
serial="${IMMICH_CI_DEVICE_SERIAL:-}"
require_ci_target "$serial" || { echo "No verified CI diagnostic target." >&2; exit 1; }
umask 077
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
timeout 30 vega exec vda -s "$serial" shell loggingctl vault --ls SYSTEM_TOMBSTONE/acr > "$scratch/index.json" || exit 1
python3 - "$scratch/index.json" <<'PY' > "$scratch/ids"
import json, re, sys
with open(sys.argv[1]) as f:
    data = json.load(f)
seen = set()
for item in data.get("artifacts", []):
    if not isinstance(item, str):
        continue
    match = re.fullmatch(r"(\d+)#crash_\d+_\d+_\d+_\d+_\d+_com_manantra_immichvegatv\.acr", item)
    if match and match[1] not in seen:
        seen.add(match[1])
        print(match[1])
        if len(seen) >= 8:
            break
PY
while IFS= read -r idx; do
  [[ "$idx" =~ ^[0-9]+$ ]] || exit 1
  require_ci_target "$serial" || exit 1
  (ulimit -f 16384; timeout 30 vega exec vda -s "$serial" shell loggingctl vault --cat SYSTEM_TOMBSTONE "$idx" > "$scratch/report-$idx.acr") || continue
  echo "App crash report $idx: $(wc -c < "$scratch/report-$idx.acr") bytes."
  # ACR may be binary. Print only bounded diagnostic strings, never raw report.
  python3 "$root/scripts/summarize-crash.py" "$scratch/report-$idx.acr"
done < "$scratch/ids"
