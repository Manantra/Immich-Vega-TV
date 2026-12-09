#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
for arch in aarch64 armv7 x86_64; do
  mkdir -p "$scratch/build/$arch-release/lib"
  printf 'fixture' > "$scratch/build/$arch-release/lib/libFixture.so"
done
cat > "$scratch/llvm-nm" <<'NM'
#!/usr/bin/env bash
[[ "$1" == --dynamic && "$2" == --undefined-only && -s "$3" ]] || exit 1
printf ' U pthread_create@GLIBC_2.34\n U dladdr@GLIBC_2.34\n'
if [[ "${TEST_DLOPEN:-0}" == 1 ]]; then
  printf ' U dlopen@GLIBC_2.34\n'
fi
NM
chmod +x "$scratch/llvm-nm"
bash "$root/scripts/verify-no-dso.sh" "$scratch" "$scratch/llvm-nm" Fixture
if TEST_DLOPEN=1 bash "$root/scripts/verify-no-dso.sh" "$scratch" "$scratch/llvm-nm" Fixture; then
  echo 'Unexpectedly accepted dlopen' >&2
  exit 1
fi
echo 'PASS: address introspection accepted, dynamic loading rejected'
