# SPDX-License-Identifier: GPL-3.0-only
"""Explicit rollback admission for diagnostics which reinstall the main app."""
import hashlib
from pathlib import Path
import re
import tempfile
from run_native_lifecycle_probe import MAIN, PROBE, command, device, until, verify_identity, vda_args, app_args

def verify_digest(package, expected):
    if package is None or not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError("Explicit restore package and lowercase SHA-256 required")
    package = Path(package)
    if package.name != "immichvegatv_aarch64.vpkg" or package.is_symlink() or not package.is_file():
        raise ValueError("Expected a regular ARM64 main restore package")
    package = package.resolve(strict=True)
    with package.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError("Restore package SHA-256 mismatch")
    return package

def verify_restore(package, expected):
    package = verify_digest(package, expected)
    validation = command("vega", "exec", "vpt", "validate", str(package), timeout=45)
    if "ABI validation passed" not in validation or "dlopen usage" in validation.lower():
        raise ValueError("Restore package validation failed")
    contents = command("vega", "exec", "vpt", "show-contents", str(package)).splitlines()
    if "lib/aarch64/libImmichTransport.so" not in contents:
        raise ValueError("Missing ARM64 main transport")
    if any("ImmichTransportProbe" in line or line.lower().endswith((".key", ".p12", ".pfx")) for line in contents):
        raise ValueError("Unexpected diagnostic or credential asset")
    if {line for line in contents if line.lower().endswith((".pem", ".crt", ".cer"))} != {"assets/immich-public-ca.pem"}:
        raise ValueError("Unexpected trust assets")
    with tempfile.TemporaryDirectory() as tmp:
        manifest = Path(tmp)/"manifest.toml"
        ca = Path(tmp)/"public-ca.pem"
        for member, dest in (("manifest.toml", manifest), ("assets/immich-public-ca.pem", ca)):
            command("vega", "exec", "vpt", "dump", str(package), member, "--dest-path", str(dest))
        verify_identity(manifest.read_text(), MAIN)
        with ca.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != "427c064216761a1e72a8b30f0d954d08cb6e4435a82091fb865afd20c8497285":
                raise ValueError("Unreviewed restore CA")
    return verify_digest(package, expected)

def add_restore_arguments(parser):
    parser.add_argument("--allow-main-reinstall",action="store_true",help="Explicit approval for possible main-app preference loss")
    parser.add_argument("--restore-package",type=Path,required=True,help="Explicit approved main ARM64 package")
    parser.add_argument("--restore-sha256",required=True,help="Expected SHA-256 of that package")

def restore_main(package, expected):
    package=verify_digest(package,expected)
    print(command(*app_args(package,MAIN),timeout=45),flush=True)
    def visible():
        return any(len(row.split())>=5 and row.split()[0]==MAIN and row.split()[4]=="VISIBLE"
                   for row in command(*vda_args("shell","vlcm list")).splitlines())
    until(visible,15,"Main not visible",.2)
    installed=device("installed-apps").splitlines()
    if MAIN not in installed or PROBE in installed:
        raise RuntimeError("Unexpected installed apps after cleanup")

def check_mapping_absent(port):
    if device("is-port-forwarded","--port",port,"--forward","false")!="false":
        raise RuntimeError("Reverse mapping still present")
