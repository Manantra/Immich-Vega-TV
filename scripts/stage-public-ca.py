#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Stage a reviewed, hash-pinned Mozilla CA extract, never trust an unpinned update."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

REVISION = "2026-11-05"
SHA256 = "427c064216761a1e72a8b30f0d954d08cb6e4435a82091fb865afd20c8497285"
CERTIFICATES = 118
URL = f"https://curl.se/ca/cacert-{REVISION}.pem"

def verify(data):
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Pinned public CA bundle SHA256 mismatch")
    if (data.count(b"-----BEGIN CERTIFICATE-----") != CERTIFICATES
            or data.count(b"-----END CERTIFICATE-----") != CERTIFICATES
            or b"PRIVATE KEY" in data):
        raise ValueError("Unexpected public CA bundle structure")

def stage(destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        verify(destination.read_bytes())
    else:
        with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
            candidate = Path(scratch) / "bundle.pem"
            subprocess.run(["curl", "--proto", "=https", "--proto-redir", "=https",
                            "--tlsv1.2", "--fail", "--silent", "--show-error",
                            "--location", "--max-redirs", "3", "--max-time", "60",
                            "--output", str(candidate), URL], check=True)
            verify(candidate.read_bytes())
            candidate.rename(destination)
    print(f"Verified Mozilla CA extract {REVISION}: {CERTIFICATES} certificates")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 scripts/stage-public-ca.py DESTINATION")
    stage(Path(sys.argv[1]))
