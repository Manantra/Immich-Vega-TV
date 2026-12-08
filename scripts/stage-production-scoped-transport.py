#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Stage a fresh production-scoped candidate SDK module, not a released module."""
import importlib.util
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
TRANSPORT=ROOT/"native/transport"
CANDIDATE=ROOT/"tests/cares-vega"
NAME="ImmichScopedTransport"
PACKAGE="@amazon-devices/immichscopedtransport"
SHARED=("GalleryPageBudget.h","GalleryPrivatePage.h","ImageRecoveryRoot.h",
        "PrivateImages.h","RecoverablePrivateImages.h","ManagedWorker.h",
        "ManagedSession.h","ScopedImageSession.h","MultiTransfer.h")

def replace_once(text,old,new):
    if text.count(old)!=1:
        raise ValueError("Unexpected source anchor")
    return text.replace(old,new)

def resolver_cmake():
    cmake=(TRANSPORT/"Curl.cmake").read_text()
    cmake=replace_once(cmake,
        'if(NOT DEFINED IMMICH_TRANSPORT_TARGET)\n  set(IMMICH_TRANSPORT_TARGET ImmichTransportProbe)\nendif()',
        'if(NOT IMMICH_TRANSPORT_TARGET STREQUAL "ImmichScopedTransport")\n  message(FATAL_ERROR "Wrong scoped candidate target")\nendif()')
    cmake=replace_once(cmake,'include("${CMAKE_CURRENT_LIST_DIR}/OpenSSL.cmake")',
        'include("${CMAKE_CURRENT_LIST_DIR}/OpenSSL.cmake")\ninclude("${CMAKE_CURRENT_LIST_DIR}/Cares.cmake")')
    cmake=replace_once(cmake,'DEPENDS immich_openssl','DEPENDS immich_openssl immich_cares')
    cmake=replace_once(cmake,'-DBUILD_CURL_EXE=OFF',
        '-DENABLE_ARES=ON -DENABLE_THREADED_RESOLVER=OFF\n'
        '    -DCARES_USE_STATIC_LIBS=ON\n'
        '    "-DCARES_INCLUDE_DIR=${IMMICH_CARES_PREFIX}/include"\n'
        '    "-DCARES_LIBRARY=${IMMICH_CARES_PREFIX}/lib/libcares.a"\n'
        '    -DBUILD_CURL_EXE=OFF')
    cmake=replace_once(cmake,'"${IMMICH_CURL_PREFIX}/lib/libcurl.a"\n  "${IMMICH_OPENSSL_PREFIX}/lib/libssl.a"',
        '"${IMMICH_CURL_PREFIX}/lib/libcurl.a"\n  "${IMMICH_CARES_PREFIX}/lib/libcares.a"\n  "${IMMICH_OPENSSL_PREFIX}/lib/libssl.a"')
    return cmake

def cares_cmake():
    text=(CANDIDATE/"Cares.cmake").read_text()
    return replace_once(text,
        '# Isolated diagnostic only. Never include in the production native module.\n'
        'if(NOT IMMICH_TRANSPORT_TARGET STREQUAL "ImmichTransportProbe")\n'
        '  message(FATAL_ERROR "c-ares candidate is diagnostic-only")',
        '# Scoped production candidate only; release approval still required.\n'
        'if(NOT IMMICH_TRANSPORT_TARGET STREQUAL "ImmichScopedTransport")\n'
        '  message(FATAL_ERROR "Wrong scoped candidate target")')

def stage(project):
    project=Path(project)
    pkg=json.loads((project/"package.json").read_text())
    if pkg.get("name")!=PACKAGE or pkg.get("kepler",{}).get("projectType")!="turbomodule":
        raise ValueError("Expected new exact SDK module")
    if any((project/name).exists() for name in ("build","dist","buildinfo.json","CMakeUserPresets.json","scoped-transport")):
        raise ValueError("Refusing staged or previously built output")
    if any("immichtransportprobe" in k.lower() for k in pkg.get("dependencies",{})):
        raise ValueError("Diagnostic dependency not permitted")
    cmake=project/"CMakeLists.txt"
    original=cmake.read_text()
    if original.count("kepler_add_turbo_module_library(ImmichScopedTransport SHARED")!=1 or "IMMICH_TRANSPORT_TARGET" in original:
        raise ValueError("Unexpected generated CMake target")
    source=project/"src/turbo-modules"/(NAME+".ts")
    if not source.is_file():
        raise ValueError("Missing generated module interface")
    multi_spec=importlib.util.spec_from_file_location("stage_multi",ROOT/"scripts/stage-multi-https.py")
    multi=importlib.util.module_from_spec(multi_spec)
    multi_spec.loader.exec_module(multi)
    deps=project/"scoped-transport"
    deps.mkdir()
    for name in SHARED:
        shutil.copyfile(CANDIDATE/name,deps/name)
    for name in ("HttpsTransport.h","OpenSSL.cmake"):
        shutil.copyfile(TRANSPORT/name,deps/name)
    for name in ("Session.cpp","Session.h"):
        shutil.copyfile(TRANSPORT/"session"/name,deps/name)
    (deps/"HttpsTransport.cpp").write_text(multi.candidate((TRANSPORT/"HttpsTransport.cpp").read_text()))
    (deps/"Curl.cmake").write_text(resolver_cmake())
    (deps/"Cares.cmake").write_text(cares_cmake())
    for name in ("ScopedTransportCore.h","ImageDimensions.h"):
        shutil.copyfile(TRANSPORT/"scoped"/name,deps/name)
    shutil.copyfile(TRANSPORT/"scoped"/(NAME+".ts"),source)
    cmake.write_text(original.rstrip()+'\n\nset(IMMICH_TRANSPORT_TARGET ImmichScopedTransport)\n'
        'include("${CMAKE_CURRENT_SOURCE_DIR}/scoped-transport/Curl.cmake")\n'
        'target_sources(ImmichScopedTransport PRIVATE scoped-transport/Session.cpp)\n')
    print("Staged exact scoped candidate sources; run SDK codegen, then install C++ adapter sources.")

def adapter(project):
    project=Path(project)
    deps=project/"scoped-transport"
    for name in ("ScopedTransportCore.h","ImageDimensions.h"):
        if (deps/name).read_bytes()!=(TRANSPORT/"scoped"/name).read_bytes():
            raise ValueError("Staged candidate mismatch")
    target=project/"kepler/turbo-modules"
    spec=(target/"generated"/(NAME+"Spec.h")).read_text()
    for name in ("openSession","switchScope","startRequest","takeRequest","releaseImage","cancel","closeSession"):
        if name not in spec:
            raise ValueError("Missing generated method")
    for suffix in (".h",".cpp"):
        shutil.copyfile(TRANSPORT/"scoped"/(NAME+suffix),target/(NAME+suffix))
    print("Staged scoped candidate C++ adapter")

if __name__=="__main__":
    if len(sys.argv)!=3 or sys.argv[1] not in ("stage","adapter"):
        raise SystemExit("Usage: stage-production-scoped-transport.py stage|adapter PROJECT")
    project=Path(sys.argv[2]).resolve()
    if project.parent!=(ROOT/".vega-local").resolve() or project.name not in ("ImmichScopedTransportCandidate","ImmichScopedTransportRetailCandidate","ImmichScopedTransportBoundedCandidate"):
        raise SystemExit("Require the independent local candidate project")
    (stage if sys.argv[1]=="stage" else adapter)(project)
