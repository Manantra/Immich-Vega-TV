#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Generate candidate HTTPS implementation from the tracked production primitive."""
import argparse
from pathlib import Path
import shutil
import json
import hashlib

ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/".vega-local"
SOURCE=LOCAL/"CaresTransportProbe"
TARGET=LOCAL/"CaresMultiTransportProbe"

def replace_once(text,old,new):
    if text.count(old)!=1:
        raise ValueError(f"Expected one anchor: {old}")
    return text.replace(old,new)

def candidate(source):
    text=replace_once(source,'#include "HttpsTransport.h"','#include "HttpsTransport.h"\n#include "MultiTransfer.h"')
    return replace_once(text,'    const auto result = curl_easy_perform(easy.get());',
        '''    const auto transfer = immich::candidate::transfer(easy, cancelled);
    if (transfer.cancelled || cancelled.load()) return {Error::cancelled, 0, {}};
    if (transfer.setupFailed || !easy) return {};
    const auto result = transfer.code;''')

def generate(output):
    output.mkdir(parents=True,exist_ok=False)
    (output/"HttpsTransport.cpp").write_text(candidate((ROOT/"native/transport/HttpsTransport.cpp").read_text()))
    shutil.copyfile(ROOT/"native/transport/HttpsTransport.h",output/"HttpsTransport.h")
    shutil.copyfile(ROOT/"tests/cares-vega/MultiTransfer.h",output/"MultiTransfer.h")

def stage():
    if TARGET.exists():
        raise ValueError("Require fresh diagnostic directory")
    pkg=json.loads((SOURCE/"package.json").read_text())
    if pkg["name"]!="@amazon-devices/immichtransportprobe" or pkg["version"]!="0.0.7":
        raise ValueError("Unexpected source project")
    if hashlib.sha256((LOCAL/"cares-evaluation/c-ares-1.34.9.tar.gz").read_bytes()).hexdigest()!="9364b70a12eb59a06830fb488d9357f90100dff0d98b23ea3593a183d43e6f2f":
        raise ValueError("Incorrect resolver archive")
    for name in ("HttpsTransport.cpp","HttpsTransport.h","OpenSSL.cmake"):
        if (SOURCE/"diagnostic-transport"/name).read_bytes()!=(ROOT/"native/transport"/name).read_bytes():
            raise ValueError("Base project differs from production primitive: "+name)
    shutil.copytree(SOURCE,TARGET,ignore=shutil.ignore_patterns(
        "build","node_modules","dist","CMakeUserPresets.json","buildinfo.json","*.tgz"))
    deps=TARGET/"diagnostic-transport"
    (deps/"HttpsTransport.cpp").write_text(candidate((ROOT/"native/transport/HttpsTransport.cpp").read_text()))
    shutil.copyfile(ROOT/"tests/cares-vega/MultiTransfer.h",deps/"MultiTransfer.h")
    print("Staged separate multi HTTPS diagnostic")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host-output",type=Path)
    args=parser.parse_args()
    if args.host_output:
        generate(args.host_output)
    else:
        stage()
