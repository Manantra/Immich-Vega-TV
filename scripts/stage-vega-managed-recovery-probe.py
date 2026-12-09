#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Stage the recovery probe from the verified private-file module."""
import hashlib
import json
from pathlib import Path
import shutil
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/".vega-local"
SOURCE=LOCAL/"CaresManagedFileTransportProbe"
TARGET=LOCAL/"CaresManagedRecoveryTransportProbe"

def main():
    if TARGET.exists():
        raise ValueError("Require fresh diagnostic directory")
    pkg=json.loads((SOURCE/"package.json").read_text())
    if (pkg["name"],pkg["version"])!=("@amazon-devices/immichtransportprobe","0.0.20"):
        raise ValueError("Unexpected base project")
    if hashlib.sha256((LOCAL/"cares-evaluation/c-ares-1.34.9.tar.gz").read_bytes()).hexdigest()!="9364b70a12eb59a06830fb488d9357f90100dff0d98b23ea3593a183d43e6f2f":
        raise ValueError("Unexpected resolver archive")
    spec=importlib.util.spec_from_file_location("stage_multi",ROOT/"scripts/stage-multi-https.py")
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    deps=SOURCE/"diagnostic-transport"
    if (deps/"HttpsTransport.cpp").read_text()!=mod.candidate((ROOT/"native/transport/HttpsTransport.cpp").read_text()):
        raise ValueError("Unexpected HTTPS source")
    for name in ("HttpsTransport.h","OpenSSL.cmake","session/Session.cpp","session/Session.h"):
        if (deps/Path(name).name).read_bytes()!=(ROOT/"native/transport"/name).read_bytes():
            raise ValueError("Transport mismatch "+name)
    for name in ("ManagedSession.h","ManagedWorker.h","MultiTransfer.h"):
        local=deps/name if name=="MultiTransfer.h" else SOURCE/"kepler/turbo-modules"/name
        if local.read_bytes()!=(ROOT/"tests/cares-vega"/name).read_bytes():
            raise ValueError("Candidate mismatch "+name)
    for name in ("ManagedFileProbe.cpp","ManagedFileProbe.h"):
        local=SOURCE/"kepler/turbo-modules"/("ImmichTransportProbe"+Path(name).suffix)
        if local.read_bytes()!=(ROOT/"tests/cares-vega"/name).read_bytes():
            raise ValueError("Adapter mismatch "+name)
    if (SOURCE/"src/turbo-modules/ImmichTransportProbe.ts").read_bytes()!=(ROOT/"tests/cares-vega/ManagedFileProbe.ts").read_bytes():
        raise ValueError("Adapter interface mismatch")
    if (SOURCE/"kepler/turbo-modules/SyntheticBridgeEnvelope.h").read_bytes()!=(ROOT/"tests/cares-vega/SyntheticBridgeEnvelope.h").read_bytes():
        raise ValueError("Synthetic envelope mismatch")
    if (SOURCE/"kepler/turbo-modules/SplitImageSession.h").read_bytes()!=(ROOT/"tests/cares-vega/SplitImageSession.h").read_bytes():
        raise ValueError("Split session mismatch")
    # The previous headers were deliberately generalized; verify the pinned
    # tested source rather than comparing to the new working tree.
    import subprocess
    for name in ("PrivateImages.h","FileImageSession.h"):
        previous=subprocess.check_output(["git","show","b52ae3bac2ca92f4e4a28bcda0fc290a68c63ba5:tests/cares-vega/"+name],cwd=ROOT)
        if (SOURCE/"kepler/turbo-modules"/name).read_bytes()!=previous:
            raise ValueError("Prior file session mismatch "+name)
    shutil.copytree(SOURCE,TARGET,ignore=shutil.ignore_patterns(
        "build","node_modules","dist","CMakeUserPresets.json","buildinfo.json","*.tgz"))
    shutil.copyfile(ROOT/"tests/cares-vega/ManagedRecoveryProbe.ts",TARGET/"src/turbo-modules/ImmichTransportProbe.ts")

if __name__=="__main__":
    main()
