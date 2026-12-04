#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
cat > "$scratch/vega" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
case "$*" in
  'exec vda devices')
    printf 'List of devices attached\n%s\n' "$TEST_DEVICES" ;;
  'exec vda -s emulator-5554 get-serialno')
    printf '%s\n' "${TEST_SERIAL_REPLY:-emulator-5554}" ;;
  'exec vda -s emulator-5556 get-serialno')
    echo emulator-5556 ;;
  'device info --device emulator-5554')
    printf '%s\n' "$TEST_INFO" ;;
  'device info --device emulator-5556')
    echo '{"simulated":true,"profile":"tv","os":"android","deviceName":"emulator-5556"}' ;;
  *) echo "Unexpected command: $*" >&2; exit 97 ;;
esac
STUB
chmod +x "$scratch/vega"
export PATH="$scratch:$PATH"
export TEST_DEVICES=$'emulator-5554\tdevice\nemulator-5556\tdevice'
export IMMICH_UI_SCENARIO=browse-focus
export TEST_INFO='{"simulated":true,"profile":"tv","os":"vega","deviceName":"emulator-5554"}'
check() { IMMICH_UI_DEVICE_SERIAL="$1" bash "$root/scripts/run-vvd-ui.sh" --preflight-only; }
reject() { if check "$1"; then echo "Unexpected target accepted: $1" >&2; exit 1; fi; }
check emulator-5554
reject ""
reject emulator-5556
reject unknown
TEST_SERIAL_REPLY=unexpected reject emulator-5554
TEST_INFO='{"simulated":false,"profile":"tv","os":"vega","deviceName":"emulator-5554"}' reject emulator-5554
TEST_DEVICES=$'emulator-5554\toffline' reject emulator-5554
TEST_DEVICES=$'emulator-5554\tdevice' check ""
echo 'PASS serial-bound UI target admission'
