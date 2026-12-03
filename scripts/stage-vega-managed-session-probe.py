#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Stage a fresh disposable managed session module."""
import hashlib
import json
from pathlib import Path
import shutil
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/".vega-local"
SOURCE=LOCAL/"CaresManagedTransportProbe"
TARGET=LOCAL/"CaresManagedSessionTransportProbe"

def main():
    if TARGET.exists():
        raise ValueError("Require fresh diagnostic directory")
    pkg=json.loads((SOURCE/"package.json").read_text())
    if (pkg["name"],pkg["version"])!=("@amazon-devices/immichtransportprobe","0.0.12"):
        raise ValueError("Unexpected base project")
    if hashlib.sha256((LOCAL/"cares-evaluation/c-ares-1.34.9.tar.gz").read_bytes()).hexdigest()!="9364b70a12eb59a06830fb488d9357f90100dff0d98b23ea3593a183d43e6f2f":
        raise ValueError("Unexpected resolver archive")
    spec=importlib.util.spec_from_file_location("stage_multi",ROOT/"scripts/stage-multi-https.py")
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    deps=SOURCE/"diagnostic-transport"
    if (deps/"HttpsTransport.cpp").read_text()!=mod.candidate((ROOT/"native/transport/HttpsTransport.cpp").read_text()):
        raise ValueError("Unexpected HTTPS source")
    for name in ("HttpsTransport.h","OpenSSL.cmake"):
        if (deps/name).read_bytes()!=(ROOT/"native/transport"/name).read_bytes():
            raise ValueError("Transport mismatch "+name)
    if (deps/"MultiTransfer.h").read_bytes()!=(ROOT/"tests/cares-vega/MultiTransfer.h").read_bytes():
        raise ValueError("Transfer driver mismatch")
    shutil.copytree(SOURCE,TARGET,ignore=shutil.ignore_patterns(
        "build","node_modules","dist","CMakeUserPresets.json","buildinfo.json","*.tgz"))
    shutil.copyfile(ROOT/"tests/cares-vega/ManagedSessionProbe.ts",TARGET/"src/turbo-modules/ImmichTransportProbe.ts")
    for name in ("Session.cpp","Session.h"):
        shutil.copyfile(ROOT/"native/transport/session"/name,TARGET/"diagnostic-transport"/name)
    cmake=TARGET/"CMakeLists.txt"
    cmake.write_text(cmake.read_text()+'\ntarget_sources(ImmichTransportProbe PRIVATE diagnostic-transport/Session.cpp)\n')

if __name__=="__main__":
    main()
