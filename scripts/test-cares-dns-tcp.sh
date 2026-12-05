#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
prefix="${1:?Provide the isolated c-ares 1.34.9 build prefix}"
test -f "$prefix/lib/libcares.a"
test -f "$prefix/lib/pkgconfig/libcares.pc"
export PKG_CONFIG_PATH=
export PKG_CONFIG_LIBDIR="$prefix/lib/pkgconfig"
test "$(pkg-config --modversion libcares)" = "1.34.9"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
c++ -std=c++17 -Wall -Wextra -Werror $(pkg-config --static --cflags libcares) \
  tests/cares-vega/dns-host-runner.cpp "$prefix/lib/libcares.a" \
  $(pkg-config --static --libs-only-other libcares) $(pkg-config --static --libs-only-l libcares | sed 's/-lcares//') \
  -pthread -o "$scratch/probe"
python3 - "$scratch/probe" <<'PY'
import subprocess,sys,tempfile,time
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    log=Path(tmp)/"fixture.log"
    with log.open("w") as out:
        fixture=subprocess.Popen([sys.executable,"-u","tests/vega_dns_tcp_fixture.py","serve"],stdout=out,stderr=subprocess.STDOUT)
    probe=None
    try:
        deadline=time.monotonic()+3
        while not log.read_text().startswith("READY\n"):
            if time.monotonic()>deadline or fixture.poll() is not None:raise RuntimeError("fixture not ready")
            time.sleep(.025)
        probe=subprocess.Popen([sys.argv[1]],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        deadline=time.monotonic()+5
        while '"event": "stall"' not in log.read_text():
            if time.monotonic()>deadline or probe.poll() is not None:raise RuntimeError("no query")
            time.sleep(.025)
        output,_=probe.communicate("stop\n",timeout=8)
        if probe.returncode!=0:raise RuntimeError("native worker failed")
        print(output)
        subprocess.run([sys.executable,"tests/vega_dns_tcp_fixture.py","verify",str(log)],check=True)
    finally:
        if probe and probe.poll() is None:probe.kill();probe.wait()
        if fixture.poll() is None:fixture.terminate();fixture.wait(timeout=5)
PY
