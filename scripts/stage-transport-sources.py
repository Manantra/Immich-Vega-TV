#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Stage pinned upstream source releases. Does not install or compile anything."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

RELEASES = (
    ("curl-8.23.0.tar.xz",
     "https://github.com/curl/curl/releases/download/curl-8_23_0/curl-8.23.0.tar.xz",
     "8dadd7d2536a314f982ad05a651b713f426bf7d02cc2c76cffb9796f2218e6c5"),
    ("openssl-3.5.10.tar.gz",
     "https://github.com/openssl/openssl/releases/download/openssl-3.5.10/openssl-3.5.10.tar.gz",
     "809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03"),
)


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def stage(root):
    root.mkdir(parents=True, exist_ok=True)
    for name, url, expected in RELEASES:
        path = root / name
        if not path.exists():
            with tempfile.TemporaryDirectory(dir=root) as scratch:
                download = Path(scratch) / name
                subprocess.run([
                    "curl", "--proto", "=https", "--proto-redir", "=https",
                    "--tlsv1.2", "--fail", "--silent", "--show-error",
                    "--location", "--max-redirs", "5", "--connect-timeout", "15",
                    "--max-time", "180", "--output", str(download), url
                ], check=True)
                if digest(download) != expected:
                    raise ValueError(f"SHA256 mismatch: {name}")
                download.rename(path)
        if digest(path) != expected:
            raise ValueError(f"SHA256 mismatch: {name}; refuse cached file")
        print(f"Verified upstream archive: {name} sha256:{expected}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 scripts/stage-transport-sources.py DESTINATION")
    stage(Path(sys.argv[1]))
