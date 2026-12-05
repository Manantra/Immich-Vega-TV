#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Read-only evidence of resolver configuration and native link inputs."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import subprocess

spec = importlib.util.spec_from_file_location(
    "native_inventory", Path(__file__).with_name("inventory-vega-native.py"))
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)

def exactly_one(items, description):
    matches = list(items)
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous " + description)
    return matches[0]

def cache_bool(cache, name):
    return exactly_one(re.findall(r"^" + name + r":BOOL=(ON|OFF)$", cache, re.M), name) == "ON"

def macro(config, name):
    lines = re.findall(r"^(?:#define " + name + r" 1|/\* #undef " + name + r" \*/)$", config, re.M)
    return exactly_one(lines, name).startswith("#define")

def resolver(cache, config):
    threaded = cache_bool(cache, "ENABLE_THREADED_RESOLVER")
    ares = cache_bool(cache, "ENABLE_ARES")
    if (threaded != macro(config, "USE_RESOLV_THREADED") or
            ares != macro(config, "USE_RESOLV_ARES") or (threaded and ares)):
        raise ValueError("Inconsistent resolver configuration")
    return "threaded" if threaded else "c-ares" if ares else "synchronous"

def symbols(output):
    return {match.group(1).split("@", 1)[0] for line in output.splitlines()
            if (match := re.search(r"\s(?:[A-Za-z])\s(\S+)$", line))}

def audit(project, nm):
    project = project.resolve(strict=True)
    nm = nm.absolute() # LLVM dispatches by executable name; preserve symlink.
    results = {}
    for arch in native.ARCHES:
        folder = project / "build/private/vodka" / (arch + "-release")
        ninja = exactly_one(folder.glob("root_*/build.ninja"), arch + " link metadata")
        curl_archive = exactly_one(
            [(ninja.parent / arg).resolve(strict=True)
             for arg in native.link_fields(ninja.read_text())["LINK_LIBRARIES"]
             if Path(arg).name == "libcurl.a"], arch + " libcurl link input")
        cache = exactly_one(folder.glob("root_*/immich_curl-prefix/src/immich_curl-build/CMakeCache.txt"), arch + " curl cache")
        config = exactly_one(folder.glob("root_*/immich_curl-prefix/src/immich_curl-build/lib/curl_config.h"), arch + " curl config")
        backend = resolver(cache.read_text(), config.read_text())
        module = project / "build" / (arch + "-release") / "lib/libImmichTransport.so"
        defined = symbols(subprocess.check_output([str(nm), "--defined-only", str(curl_archive)], text=True))
        imports = symbols(subprocess.check_output([str(nm), "-D", "--undefined-only", str(module)], text=True))
        thread_evidence = {"Curl_thrdpool_destroy", "Curl_async_thrdd_multi_destroy"}
        if backend == "threaded" and not thread_evidence <= defined:
            raise ValueError("Threaded resolver archive evidence missing")
        results[arch] = {
            "resolver": backend,
            "cache_sha256": native.digest(cache),
            "config_sha256": native.digest(config),
            "linked_curl_archive_sha256": native.digest(curl_archive),
            "module_sha256": native.digest(module),
            "resolver_archive_symbols": sorted(thread_evidence & defined),
            "module_imports": sorted(imports & {"getaddrinfo", "freeaddrinfo", "pthread_create", "pthread_join", "pthread_detach"}),
        }
    return {"architectures": results,
            "limitations": ["Build configuration and linked archive symbols are not a runtime thread trace.",
                            "Module imports do not attribute thread creation to particular code.",
                            "No DNS timeout or dynamic-unload guarantee is inferred."]}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("nm", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.project, args.nm), indent=2, sort_keys=True))
