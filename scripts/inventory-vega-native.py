#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Inventory explicit native link inputs and ELF dependencies, not a full SBOM."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess

ARCHES = ("aarch64", "armv7", "x86_64")

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def sdk_origin(path):
    parts = path.resolve(strict=True).parts
    if "packages" in parts:
        index = parts.index("packages")
        if len(parts) > index + 2:
            return "/".join(parts[index+1:index+3])
    return None

MODULES = ("ImmichTransport", "ImmichScopedTransport")

def link_fields(ninja, module="ImmichTransport"):
    if module not in MODULES:
        raise ValueError("Unsupported module identity")
    marker = "build lib" + module + ".so:"
    matches = [s for s in ninja.splitlines() if s.startswith(marker)]
    if len(matches) != 1:
        raise ValueError("Expected exactly one selected module link target")
    block = ninja.split(marker, 1)[1].split("\n\n", 1)[0]
    fields = {}
    for field in ("LINK_LIBRARIES", "LANGUAGE_COMPILE_FLAGS"):
        lines = re.findall(r"^  " + field + r" = (.*)$", block, re.M)
        if len(lines) != 1:
            raise ValueError("Missing or ambiguous native linker field: " + field)
        fields[field] = shlex.split(lines[0])
    return fields

def needed(output):
    values = re.findall(r"\(NEEDED\).*?\[([^\]]+)\]", output)
    if not values or len(set(values)) != len(values):
        raise ValueError("Missing or ambiguous ELF NEEDED entries")
    if any("/" in s or "\\" in s for s in values):
        raise ValueError("Unexpected path in ELF dependencies")
    return sorted(values)

def inventory(project, readelf, module="ImmichTransport", arches=ARCHES):
    if module not in MODULES or not arches or len(set(arches)) != len(arches) or any(a not in ARCHES for a in arches):
        raise ValueError("Unsupported module or architecture selection")
    project = project.resolve(strict=True)
    # LLVM selects its output format by executable name; preserve the readelf symlink.
    readelf = readelf.absolute()
    if not readelf.is_file():
        raise ValueError("Missing SDK llvm-readelf")
    result = {}
    for arch in arches:
        folder = project / "build/private/vodka" / (arch + "-release")
        candidates = list(folder.glob("root_*/build.ninja"))
        if len(candidates) != 1:
            raise ValueError("Missing or ambiguous SDK build for " + arch)
        ninja = candidates[0]
        fields = link_fields(ninja.read_text(), module)
        libraries = []
        switches = []
        for arg in fields["LINK_LIBRARIES"]:
            if arg.endswith((".a", ".so")):
                path = (ninja.parent / arg).resolve(strict=True)
                libraries.append({
                    "name": path.name,
                    "kind": "static-archive" if path.suffix == ".a" else "shared-link-input",
                    "sdk_package": sdk_origin(path),
                    "sha256": digest(path),
                })
            elif arg.startswith("-l"):
                switches.append(arg)
            elif not arg.startswith("-Wl,-rpath,"):
                raise ValueError("Unrecognized explicit linker argument")
        flags = fields["LANGUAGE_COMPILE_FLAGS"]
        runtime = []
        for name in ("c++", "c++abi", "unwind"):
            if any("-l"+name in s.split(",") for s in flags):
                runtime.append(name)
        if "-static-libgcc" in flags:
            runtime.append("gcc/compiler-runtime (driver-selected)")
        binary = project / "build" / (arch + "-release") / ("lib/lib" + module + ".so")
        output = subprocess.run([str(readelf), "-d", str(binary)], check=True,
                                capture_output=True, text=True).stdout
        result[arch] = {
            "module_sha256": digest(binary),
            "link_metadata_sha256": digest(ninja),
            "explicit_libraries": libraries,
            "library_switches": switches,
            "driver_runtime_requests": runtime,
            "elf_needed": needed(output),
        }
    return {
        "status": "draft native linkage evidence; not release clearance or full SBOM",
        "module": module,
        "architectures": result,
        "limitations": [
            "Archive link inputs do not identify every archive member retained in the final ELF.",
            "Compiler-driver runtime requests are not a resolved runtime archive inventory.",
            "ELF NEEDED entries are direct runtime dependencies, not a transitive OS inventory.",
            "SDK package identifiers and digests do not establish redistribution permission.",
        ],
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("readelf", type=Path)
    parser.add_argument("--module", choices=MODULES, default="ImmichTransport")
    parser.add_argument("--arch", choices=ARCHES, action="append")
    args = parser.parse_args()
    print(json.dumps(inventory(args.project, args.readelf, args.module, args.arch or ARCHES), indent=2, sort_keys=True))
