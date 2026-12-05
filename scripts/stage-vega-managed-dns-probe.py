#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Stage a separate owned DNS probe; preserve the verified HTTPS probe."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/".vega-local"
SOURCE=LOCAL/"CaresManagedTransportProbe"
TARGET=LOCAL/"CaresManagedDnsTransportProbe"

def main():
    if TARGET.exists():
        raise ValueError("Require fresh diagnostic directory")
    pkg=json.loads((SOURCE/"package.json").read_text())
    if (pkg["name"],pkg["version"])!=("@amazon-devices/immichtransportprobe","0.0.12"):
        raise ValueError("Unexpected base project")
    if hashlib.sha256((LOCAL/"cares-evaluation/c-ares-1.34.9.tar.gz").read_bytes()).hexdigest()!="9364b70a12eb59a06830fb488d9357f90100dff0d98b23ea3593a183d43e6f2f":
        raise ValueError("Unexpected c-ares source")
    for name in ("ManagedWorker.h", "ManagedProbe.ts"):
        existing=SOURCE/("kepler/turbo-modules/ManagedWorker.h" if name.endswith(".h") else "src/turbo-modules/ImmichTransportProbe.ts")
        if existing.read_bytes()!=(ROOT/"tests/cares-vega"/name).read_bytes():
            raise ValueError("Base mismatch "+name)
    if (SOURCE/"diagnostic-transport/MultiTransfer.h").read_bytes()!=(ROOT/"tests/cares-vega/MultiTransfer.h").read_bytes():
        raise ValueError("Transfer driver mismatch")
    shutil.copytree(SOURCE,TARGET,ignore=shutil.ignore_patterns(
        "build","node_modules","dist","CMakeUserPresets.json","buildinfo.json","*.tgz"))

if __name__=="__main__":
    main()
