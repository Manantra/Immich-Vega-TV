# SPDX-License-Identifier: GPL-3.0-only
"""Read-only process guard for the isolated minimal-network offline UI test."""
import subprocess

COMPONENT="com.manantra.immichscopedminimalnet.main"

def read_identity(command=subprocess.check_output):
    if command(["sysctl","-n","kern.memorystatus_vm_pressure_level"],
               text=True,timeout=5).strip()!="1":
        raise RuntimeError("Host memory pressure changed")
    raw=command(["vega","exec","vda","-s","emulator-5554","shell",
                 "vlcm list --app-id "+COMPONENT],text=True,timeout=15)
    rows=[line.split() for line in raw.splitlines() if line.strip()]
    if (len(rows)!=2 or rows[0][:5]!=["application","type","pid","id","state"] or
        len(rows[1])<5 or rows[1][0]!=COMPONENT or rows[1][4]!="VISIBLE" or
        not all(v.isascii() and v.isdecimal() and int(v)>0 for v in rows[1][2:4])):
        raise RuntimeError("Minimal-network candidate is not uniquely visible")
    return tuple(rows[1][2:4])

def ensure_identity(expected,command=subprocess.check_output):
    if expected is None or read_identity(command)!=expected:
        raise RuntimeError("Minimal-network candidate identity changed")
