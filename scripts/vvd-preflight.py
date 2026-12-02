# SPDX-License-Identifier: GPL-3.0-only
"""Check KVM on an experimental Linux VVD host without changing system settings."""
import fcntl
import os
import platform
import sys

if platform.system() != "Linux" or platform.machine() != "x86_64":
    sys.exit("This CI preflight targets Linux x86_64 only.")
try:
    with open("/dev/kvm", "r+b", buffering=0) as kvm:
        api = fcntl.ioctl(kvm.fileno(), 0xAE00, 0)
        if api != 12:
            sys.exit(f"Unexpected KVM API version: {api}")
except OSError as exc:
    sys.exit(f"KVM unavailable or inaccessible: {exc}")
free = os.statvfs(".")
print(f"KVM API {api} accessible; {free.f_bavail * free.f_frsize // (1024**3)} GiB free.")
print("This checks KVM access, not whether Vega Virtual Device can boot.")
