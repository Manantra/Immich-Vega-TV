#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Collect verified transport license evidence, not a complete release notice."""
import argparse
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import tarfile

ROOT = Path(__file__).resolve().parents[1]
MPL_URL = "https://www.mozilla.org/media/MPL/2.0/index.f75d2927d3c1.txt"
CARES_SHA256 = "9364b70a12eb59a06830fb488d9357f90100dff0d98b23ea3593a183d43e6f2f"
MPL_SHA256 = "3f3d9e0024b1921b067d6f7f88deb4a60cbe7a78e76c64e3f1d7fc3b779b9d04"

def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

sources = load("transport_sources", "stage-transport-sources.py")
ca = load("public_ca", "stage-public-ca.py")

def license_member(archive, name):
    with tarfile.open(archive, "r:*") as stream:
        member = stream.getmember(name)
        if not member.isfile() or not 0 < member.size <= 1000000:
            raise ValueError(f"Unexpected license member: {name}")
        return stream.extractfile(member).read()

def collect(upstream, ca_file, mpl_file, destination, cares_archive=None):
    if destination.exists() or destination.is_symlink():
        raise ValueError("Refusing existing evidence destination")
    for name, _, expected in sources.RELEASES:
        if sources.digest(upstream / name) != expected:
            raise ValueError(f"Archive integrity failure: {name}")
    ca.verify(ca_file.read_bytes())
    mpl = mpl_file.read_bytes()
    if hashlib.sha256(mpl).hexdigest() != MPL_SHA256:
        raise ValueError("MPL license integrity failure")
    contents = {
        "curl-COPYING.txt": license_member(upstream / sources.RELEASES[0][0], "curl-8.23.0/COPYING"),
        "OpenSSL-LICENSE.txt": license_member(upstream / sources.RELEASES[1][0], "openssl-3.5.10/LICENSE.txt"),
        "MPL-2.0.txt": mpl,
        "GPL-3.0.txt": (ROOT / "LICENSE").read_bytes(),
    }
    note = [
        "DRAFT TRANSPORT LICENSE EVIDENCE — NOT A RELEASE CLEARANCE",
        "Application source: https://github.com/Manantra/Immich-Vega-TV",
        "Project license: GPL-3.0; see GPL-3.0.txt.",
        "libcurl and OpenSSL: original license texts from the pinned upstream archives.",
    ]
    for name, url, expected in sources.RELEASES:
        note.extend([name, url, "SHA256: " + expected])
    if cares_archive is not None:
        if sources.digest(cares_archive) != CARES_SHA256:
            raise ValueError("c-ares candidate archive integrity failure")
        contents["c-ares-LICENSE.md"] = license_member(cares_archive, "c-ares-1.34.9/LICENSE.md")
        contents["c-ares-AUTHORS.txt"] = license_member(cares_archive, "c-ares-1.34.9/AUTHORS")
        note.extend([
            "Optional diagnostic candidate: c-ares 1.34.9 (MIT).",
            "Source project: https://c-ares.org/",
            "SHA256: " + CARES_SHA256,
            "Original LICENSE.md and AUTHORS from the pinned input.",
            "Presence in this draft does not establish inclusion in a production package.",
        ])
    note.extend([
        "Mozilla CA extract: MPL-2.0; original PEM preserved separately.",
        ca.URL, "SHA256: " + ca.SHA256,
        "License text source: " + MPL_URL, "SHA256: " + MPL_SHA256,
        "Exact Mozilla source reproduction is verified separately by verify-ca-source.py; this notice collection alone does not contain that evidence.",
        "Incomplete: SDK and JavaScript dependency notices, corresponding-source delivery,",
        "distribution terms, branding and codec review remain release gates.",
        "This collection is local evidence only; do not treat it as a distribution grant.",
        "",
    ])
    contents["SOURCES.txt"] = "\n".join(note).encode("utf-8")
    manifest = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                       for name, data in sorted(contents.items()))
    contents["SHA256SUMS"] = manifest.encode("ascii")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
        staged = Path(scratch) / "evidence"
        staged.mkdir()
        for name, data in contents.items():
            (staged / name).write_bytes(data)
        if destination.exists() or destination.is_symlink():
            raise ValueError("Evidence destination appeared during staging")
        staged.rename(destination)
    print(f"Collected {len(contents)} draft transport evidence files")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("upstream", "ca_file", "mpl_file", "destination"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--cares-archive", type=Path, help="Optional pinned diagnostic c-ares archive")
    args = parser.parse_args()
    collect(args.upstream, args.ca_file, args.mpl_file, args.destination, args.cares_archive)
