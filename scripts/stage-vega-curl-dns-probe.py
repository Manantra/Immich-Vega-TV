#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Fresh libcurl DNS diagnostic; preserve both older candidates."""
import hashlib
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/".vega-local"
SOURCE=LOCAL/"CaresDnsTransportProbe"
TARGET=LOCAL/"CaresCurlDnsTransportProbe"

def replace_once(text, old, new):
    if text.count(old)!=1:
        raise ValueError(f"Expected one anchor: {old}")
    return text.replace(old,new)

def main():
    if TARGET.exists():
        raise ValueError("Require fresh diagnostic directory")
    pkg=json.loads((SOURCE/"package.json").read_text())
    if pkg["name"]!="@amazon-devices/immichtransportprobe" or pkg["version"]!="0.0.8":
        raise ValueError("Unexpected original diagnostic project")
    if hashlib.sha256((LOCAL/"cares-evaluation/c-ares-1.34.9.tar.gz").read_bytes()).hexdigest()!="9364b70a12eb59a06830fb488d9357f90100dff0d98b23ea3593a183d43e6f2f":
        raise ValueError("Incorrect resolver archive")
    shutil.copytree(SOURCE,TARGET,ignore=shutil.ignore_patterns(
        "build","node_modules","dist","CMakeUserPresets.json","buildinfo.json","*.tgz"))
    cpp=TARGET/"kepler/turbo-modules/ImmichTransportProbe.cpp"
    shutil.copyfile(ROOT/"tests/cares-vega/CurlDnsProbe.h",cpp.with_name("CurlDnsProbe.h"))
    s=replace_once(cpp.read_text(),'#include "DnsProbe.h"','#include "DnsProbe.h"\n#include "CurlDnsProbe.h"')
    s=replace_once(s,'        bool recognized = true;', '''        if (scenario == "curl-dns") {
            request.path = "/__curl_dns";
            startRequest(state, id, std::move(request), false, promise);
            return;
        }
        bool recognized = true;''')
    s=replace_once(s,'            http::Response response;', '''            const bool curlDns = request.path == "/__curl_dns";
            http::Response response;''')
    s=replace_once(s,'                if (dns) result = dnsprobe::run','                if (curlDns) result = curldnsprobe::run(job->cancelled);\n                else if (dns) result = dnsprobe::run')
    s=replace_once(s,'if (!dns && job->cancelled)','if (!dns && !curlDns && job->cancelled)')
    cpp.write_text(s)
    print("Staged separate libcurl DNS diagnostic")

if __name__=="__main__":
    main()
