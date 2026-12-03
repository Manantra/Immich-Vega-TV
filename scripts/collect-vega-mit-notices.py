#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Collect version-pinned MIT notices for the inspected Vega app bundle."""
import argparse
import hashlib
import importlib.util
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("bundle_inventory", ROOT / "scripts/inventory-vega-bundle.py")
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)

# Package name, installed version, license digest, evidence filename.
REVIEWED = (
    ("@babel/runtime", "7.29.17", "117da2af0d4ce0fe1c8e19b5cff9dcd806adf973d328d27b11d4448c4ff24f76", "babel-runtime-MIT.txt"),
    ("base64-js", "1.5.1", "5b37224c080cdcc97c871ada971c224e9926370fe74f11b539aa1cf9f3b1aca1", "base64-js-MIT.txt"),
    ("eventemitter3", "4.0.7", "3aecc12b1cb28832b5f65ab64291de96568c3f236a74d646281b4491f7bcadbf", "eventemitter3-MIT.txt"),
    ("@react-native/js-polyfills", "0.83.0", "da6d3703ed11cbe42bd212c725957c98da23cbff1998c05fa4b3d976d1a58e93", "react-native-polyfills-MIT.txt"),
)
POLYFILLS = "@react-native/js-polyfills"
UPSTREAM = "https://raw.githubusercontent.com/facebook/react-native/v0.83.0/"
POLYFILLS_FILES = {
    "console.js": "3446f28d3f79e91ed37f40f56faf520fc9f914e30566879b4605db05cacfa9f2",
    "error-guard.js": "c33e093d444a963723050ff6c98d285bed5290ce59001d72f5fbf8b10440e13c",
}

def verified(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Unreviewed file bytes: {path.name}")
    return data

def collect(project, upstream, destination):
    project = project.resolve(strict=True)
    if destination.exists() or destination.is_symlink():
        raise ValueError("Refusing existing evidence destination")
    inventory = bundle.inventory(project)
    candidates = [p for p in inventory["bundled_packages"] if p["declared_license"] == "MIT"]
    expected = {(name, version) for name, version, _, _ in REVIEWED}
    actual = {(p["name"], p["installed_version"]) for p in candidates}
    if actual != expected or len(candidates) != len(expected):
        raise ValueError("Unreviewed MIT dependency set")
    contents = {}
    note = ["DRAFT MIT NOTICE EVIDENCE — NOT A COMPLETE RELEASE NOTICE",
            "Source map SHA256: " + inventory["sha256"]["source_map"],
            "Hermes bundle SHA256: " + inventory["sha256"]["hermes_bundle"],
            "Package lock SHA256: " + inventory["sha256"]["package_lock"], ""]
    for name, version, sha, filename in REVIEWED:
        record = next(p for p in candidates if p["name"] == name)
        location = (project / record["package_path"]).resolve(strict=True)
        location.relative_to(project)
        if name == POLYFILLS:
            for source, source_sha in POLYFILLS_FILES.items():
                if verified(upstream / source, source_sha) != verified(location / source, source_sha):
                    raise ValueError("Polyfills source mismatch")
            if record["mapped_sources"] != len(POLYFILLS_FILES):
                raise ValueError("Unreviewed polyfills source count")
            license_path = upstream / "LICENSE"
            note.append("Polyfills original notice: " + UPSTREAM + "LICENSE")
        else:
            license_path = location / "LICENSE"
        contents[filename] = verified(license_path, sha)
        note.append(f"{name} {version}: {filename}; SHA256 {sha}")
    note.extend(["", "Only the reviewed MIT package instances are covered.",
                 "Amazon program materials, native libraries and other notices remain separate.",
                 "No SDK files or source-map contents are copied.", ""])
    contents["SOURCES.txt"] = "\n".join(note).encode("utf-8")
    contents["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n"
        for name, data in sorted(contents.items())).encode("ascii")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
        staging = Path(scratch) / "evidence"
        staging.mkdir()
        for name, data in contents.items():
            (staging / name).write_bytes(data)
        if destination.exists() or destination.is_symlink():
            raise ValueError("Evidence destination appeared during staging")
        staging.rename(destination)
    print(f"Collected {len(contents)} draft MIT evidence files")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("project", "upstream", "destination"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    collect(args.project, args.upstream, args.destination)
