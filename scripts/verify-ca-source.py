#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Verify and reproduce the reviewed public CA extract offline."""
import argparse
import datetime
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("public_ca", ROOT / "scripts/stage-public-ca.py")
ca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ca)
MOZILLA_COMMIT = "7ff62457dcf126523608e2f4b90d232d49d58185"
CURL_COMMIT = "a7342f165557f6889e6ba9ba193f0499b5084327"
INPUTS = {
    "certdata.txt": (
        "https://raw.githubusercontent.com/mozilla-firefox/firefox/" + MOZILLA_COMMIT +
        "/security/nss/lib/ckfw/builtins/certdata.txt",
        "3ec2b4d240dc12c747eaf450061db84af757c483bbda302f9e29ceb5d70be510"),
    "mk-ca-bundle.pl": (
        "https://raw.githubusercontent.com/curl/curl/" + CURL_COMMIT + "/scripts/mk-ca-bundle.pl",
        "a70b45f335e51177748dbc29b3041964e4921c00554ca389ae05598a6f418659"),
    "COPYING": (
        "https://raw.githubusercontent.com/curl/curl/" + CURL_COMMIT + "/COPYING",
        "82f2f4427d6545ee5aaac4f0b80428da6cc8ba41c2cf5da3a03680ec327b9681"),
}
TIMESTAMP = int(datetime.datetime(2026, 11, 5, 4, 12, 1, tzinfo=datetime.timezone.utc).timestamp())

def verify_inputs(source):
    result = {}
    for name, (_, expected) in INPUTS.items():
        data = (source / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Unreviewed CA source input: " + name)
        result[name] = data
    return result

def reproduce(source, bundle, output):
    if output.exists() or output.is_symlink():
        raise ValueError("Refusing existing evidence destination")
    original = bundle.read_bytes()
    ca.verify(original)
    inputs = verify_inputs(source)
    if ("## SHA256: " + INPUTS["certdata.txt"][1]).encode("ascii") not in original:
        raise ValueError("Bundle source hash header mismatch")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        staged = Path(scratch) / "evidence"
        staged.mkdir()
        for name, data in inputs.items():
            (staged / name).write_bytes(data)
        os.utime(staged / "certdata.txt", (TIMESTAMP, TIMESTAMP))
        subprocess.run(["perl", "mk-ca-bundle.pl", "-n", "-q", "reproduced.pem"],
                       cwd=staged, check=True, timeout=60)
        regenerated = (staged / "reproduced.pem").read_bytes()
        ca.verify(regenerated)
        if regenerated != original:
            raise ValueError("Reproduced CA bundle differs")
        note = ["DRAFT CA SOURCE EVIDENCE — NOT RELEASE CLEARANCE",
                "Mozilla source commit: " + MOZILLA_COMMIT,
                "curl converter commit: " + CURL_COMMIT,
                "Converter version: 1.35; offline command: perl mk-ca-bundle.pl -n -q reproduced.pem",
                "Input mtime: 2026-11-05T04:12:01Z (recorded bundle header)",
                "Mozilla certdata: MPL-2.0; converter: curl license.",
                "Output: exact match to the pinned public CA extract.",
                "This does not establish equivalence to all Mozilla browser trust policies.", ""]
        for name, (url, digest) in INPUTS.items():
            note.extend([name, url, "SHA256: " + digest])
        (staged / "SOURCES.txt").write_text("\n".join(note) + "\n", encoding="utf-8")
        files = sorted(staged.iterdir())
        manifest = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files)
        (staged / "SHA256SUMS").write_text(manifest, encoding="ascii")
        if output.exists() or output.is_symlink():
            raise ValueError("Evidence destination appeared during staging")
        staged.rename(output)
    print("Exact offline CA reproduction verified:", ca.SHA256)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "bundle", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    reproduce(args.source, args.bundle, args.output)
