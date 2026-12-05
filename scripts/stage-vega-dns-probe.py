#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Separate diagnostic based on the already staged c-ares Vega project."""
import hashlib
import shutil
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".vega-local"
SOURCE = LOCAL / "CaresTransportProbe"
TARGET = LOCAL / "CaresDnsTransportProbe"

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one anchor: {old}")
    return text.replace(old, new)

def main():
    if TARGET.exists():
        raise ValueError("Require a fresh diagnostic directory")
    pkg = json.loads((SOURCE/"package.json").read_text())
    if pkg["name"] != "@amazon-devices/immichtransportprobe" or pkg["version"] != "0.0.7":
        raise ValueError("Unexpected source project")
    if hashlib.sha256((LOCAL/"cares-evaluation/c-ares-1.34.9.tar.gz").read_bytes()).hexdigest() != "9364b70a12eb59a06830fb488d9357f90100dff0d98b23ea3593a183d43e6f2f":
        raise ValueError("Incorrect resolver archive")
    shutil.copytree(SOURCE,TARGET,ignore=shutil.ignore_patterns(
        "build","node_modules","dist","CMakeUserPresets.json","buildinfo.json","*.tgz"))
    cpp = TARGET/"kepler/turbo-modules/ImmichTransportProbe.cpp"
    shutil.copyfile(ROOT/"tests/cares-vega/DnsProbe.h", cpp.with_name("DnsProbe.h"))
    cmake=TARGET/"diagnostic-transport/Curl.cmake"
    cmake.write_text(replace_once(cmake.read_text(),
        '"${IMMICH_CURL_PREFIX}/include" "${IMMICH_OPENSSL_PREFIX}/include")',
        '"${IMMICH_CURL_PREFIX}/include" "${IMMICH_OPENSSL_PREFIX}/include" "${IMMICH_CARES_PREFIX}/include")'))
    s=replace_once(cpp.read_text(),'#include <curl/curl.h>','#include <curl/curl.h>\n#include "DnsProbe.h"')
    s=replace_once(s,'        bool recognized = true;','''        if (scenario == "dns-stall" || scenario == "dns-recovery") {
            request.path = scenario == "dns-stall" ? "/__dns_stall" : "/__dns_recovery";
            startRequest(state, id, std::move(request), false, promise);
            return;
        }
        bool recognized = true;''')
    s=replace_once(s,'            http::Response response;\n            std::string result;','''            const bool dns = request.path == "/__dns_stall" || request.path == "/__dns_recovery";
            http::Response response;
            std::string result;''')
    s=replace_once(s,'''                response = http::perform(request, job->cancelled);
                result = resultString(response, envelope);''','''                if (dns) result = dnsprobe::run(request.path == "/__dns_stall", job->cancelled);
                else {
                    response = http::perform(request, job->cancelled);
                    result = resultString(response, envelope);
                }''')
    # Do NOT allow the generic cancellation envelope to mask resolver cleanup failures.
    s=replace_once(s,'if (job->cancelled) result = resultString','if (!dns && job->cancelled) result = resultString')
    cpp.write_text(s)
    print("Separate DNS diagnostic staged")

if __name__ == "__main__":
    main()
