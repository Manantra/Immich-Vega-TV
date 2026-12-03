#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Stage a fresh disposable SDK probe with the pinned alternative resolver."""
import argparse
import shutil
import hashlib
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".vega-local"
SOURCE = LOCAL / "NativeTransportProbe"
TARGET = LOCAL / "CaresTransportProbe"
ARCHIVE = LOCAL / "cares-evaluation/c-ares-1.34.9.tar.gz"

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one anchor: {old}")
    return text.replace(old, new)

def main():
    if TARGET.exists():
        raise ValueError("Require a new diagnostic project")
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != "9364b70a12eb59a06830fb488d9357f90100dff0d98b23ea3593a183d43e6f2f":
        raise ValueError("Unexpected c-ares source archive")
    if json.loads((SOURCE / "package.json").read_text())["name"] != "@amazon-devices/immichtransportprobe":
        raise ValueError("Unexpected original SDK project")
    # Keep generated SDK source/configuration, not build outputs or installed dependencies.
    shutil.copytree(SOURCE, TARGET, ignore=shutil.ignore_patterns(
        "build", "dist", "node_modules", "CMakeUserPresets.json", "buildinfo.json", "*.tgz"))
    deps = TARGET / "diagnostic-transport"
    deps.mkdir()
    for name in ("OpenSSL.cmake", "HttpsTransport.cpp", "HttpsTransport.h"):
        shutil.copyfile(ROOT / "native/transport" / name, deps / name)
    shutil.copyfile(ROOT / "tests/cares-vega/Cares.cmake", deps / "Cares.cmake")
    cmake = (ROOT / "native/transport/Curl.cmake").read_text()
    cmake = replace_once(cmake, 'include("${CMAKE_CURRENT_LIST_DIR}/OpenSSL.cmake")',
        'include("${CMAKE_CURRENT_LIST_DIR}/OpenSSL.cmake")\ninclude("${CMAKE_CURRENT_LIST_DIR}/Cares.cmake")')
    cmake = replace_once(cmake, 'DEPENDS immich_openssl', 'DEPENDS immich_openssl immich_cares')
    cmake = replace_once(cmake, '-DBUILD_CURL_EXE=OFF',
        '-DENABLE_ARES=ON -DENABLE_THREADED_RESOLVER=OFF\n'
        '    -DCARES_USE_STATIC_LIBS=ON\n'
        '    "-DCARES_INCLUDE_DIR=${IMMICH_CARES_PREFIX}/include"\n'
        '    "-DCARES_LIBRARY=${IMMICH_CARES_PREFIX}/lib/libcares.a"\n'
        '    -DBUILD_CURL_EXE=OFF')
    cmake = replace_once(cmake, '"${IMMICH_CURL_PREFIX}/lib/libcurl.a"\n  "${IMMICH_OPENSSL_PREFIX}/lib/libssl.a"',
        '"${IMMICH_CURL_PREFIX}/lib/libcurl.a"\n  "${IMMICH_CARES_PREFIX}/lib/libcares.a"\n  "${IMMICH_OPENSSL_PREFIX}/lib/libssl.a"')
    (deps / "Curl.cmake").write_text(cmake)
    project = TARGET / "CMakeLists.txt"
    project.write_text(replace_once(project.read_text(),
        'include("${CMAKE_CURRENT_SOURCE_DIR}/../../native/transport/Curl.cmake")',
        'include("${CMAKE_CURRENT_SOURCE_DIR}/diagnostic-transport/Curl.cmake")'))
    for name in ("ImmichTransportProbe.h", "ImmichTransportProbe.cpp"):
        shutil.copyfile(ROOT / "native/transport/probe" / name, TARGET / "kepler/turbo-modules" / name)
    cpp = TARGET / "kepler/turbo-modules/ImmichTransportProbe.cpp"
    content = replace_once(cpp.read_text(), '#include <regex>', '#include <regex>\n#include <curl/curl.h>')
    content = replace_once(content, '        http::Request request{"https://127.0.0.1:18783"',
        '''        if (scenario == "resolver-version") {
            const auto* info = curl_version_info(CURLVERSION_NOW);
            const bool valid = info && info->ares && (info->features & CURL_VERSION_ASYNCHDNS)
                && std::string(info->version) == "8.23.0" && std::string(info->ares) == "1.34.9";
            promise->resolve(std::string(valid ? "curl 8.23.0 c-ares 1.34.9" : "resolver mismatch"));
            return;
        }
        http::Request request{"https://127.0.0.1:18783"''')
    cpp.write_text(content)
    print("Staged separate diagnostic module:", TARGET.name)

def stage_consumer(project=None):
    project = project if project is not None else LOCAL / "CaresNetworkProbe"
    manifest = project / "manifest.toml"
    import tomllib
    if tomllib.loads(manifest.read_text())["package"]["id"] != "com.manantra.immichvegatv.netprobe":
        raise ValueError("Unexpected diagnostic package")
    output = project / "NativeModuleCheck.tsx"
    if output.exists():
        raise ValueError("Refusing to overwrite diagnostic source")
    src = (ROOT / "tests/NativeAsyncTransportProbe.tsx").read_text()
    anchor = "      await check('direct', 'none 200 2');"
    if src.count(anchor) != 2:
        raise ValueError("Matrix anchor changed")
    src = src.replace(anchor,
        "      await check('resolver-version', 'curl 8.23.0 c-ares 1.34.9');\n" + anchor, 1)
    src = replace_once(src, "      if (passed !== 45)", """      // Anonymous public HTTPS: no synthetic or real credential sent.
      const trusted = await probe.runProbe(next(), 'public-trusted');
      if (!/^none 200 [1-9][0-9]*$/.test(trusted)) throw new Error('public trusted: ' + trusted);
      report('PASS public trusted');
      await check('public-untrusted', 'tls 0 0');
      if (passed !== 48)""")
    src = replace_once(src, "ASYNC_TRANSPORT_MATRIX", "CARES_TRANSPORT_MATRIX")
    output.write_text(src)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--consumer", action="store_true")
    mode.add_argument("--multi-consumer", action="store_true")
    args=parser.parse_args()
    if args.multi_consumer:
        stage_consumer(LOCAL / "CaresMultiNetworkProbe")
    elif args.consumer:
        stage_consumer()
    else:
        main()
