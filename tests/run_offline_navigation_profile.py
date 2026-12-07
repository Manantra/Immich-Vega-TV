#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Operator-guided PSS observation of the offline account audit; no device writes."""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import select
import sys
import time

from vvd_memory_monitor import FIELDS, MemoryMonitor

PACKAGE = "com.manantra.immichofflinenavprofile"
COMPONENT = PACKAGE + ".main"
SERIAL = "emulator-5554"
# Each confirmation describes an observed stable UI, not an automated assertion.
STEPS = (
    ("baseline", "Fresh app: Open synthetic account A prompt, no images", 0),
    ("gallery-a", "Open A; 12/12 blue thumbnails", 0),
    ("viewer-a", "Open photo 1 without slideshow; blue preview, slideshow stopped", 0),
    ("closed-a", "Background and foreground same instance; only Open B prompt", 0),
    ("idle-a-15", "Keep Open B prompt visible; do not touch controls", 15),
    ("idle-a-45", "Keep Open B prompt visible; do not touch controls", 25),
    ("gallery-b", "Open B; 12/12 orange thumbnails", 0),
    ("viewer-b", "Open photo 1 without slideshow; orange preview, slideshow stopped", 0),
    ("gallery-b-return", "Return to gallery; 12/12 orange thumbnails", 0),
    ("closed-b", "Disconnect; Both sessions closed, no images", 0),
    ("idle-b-15", "Keep Both sessions closed visible; do not touch controls", 15),
    ("idle-b-45", "Keep Both sessions closed visible; do not touch controls", 25),
)
LABELS = tuple(s[0] for s in STEPS)
AUDIT = {"A": 13, "B": 25}  # 12 gallery + one viewer; B additionally reloads 12.
LIMIT_DELTA = 150000
LIMIT_RATIO = 3

def command(*args, timeout=20):
    return subprocess.check_output(args, text=True, timeout=timeout).strip()

def device(*args):
    return command("vega", "exec", "vda", "-s", SERIAL, *args)

def visible_instance(text):
    rows = [r.split() for r in text.splitlines() if r.split() and r.split()[0] == COMPONENT]
    if len(rows) != 1 or len(rows[0]) < 5 or rows[0][4] != "VISIBLE":
        raise ValueError("Expected one visible exact diagnostic component")
    pid, instance = int(rows[0][2]), int(rows[0][3])
    if pid <= 0 or instance <= 0:
        raise ValueError("Invalid process or instance")
    return pid, instance

def state():
    return visible_instance(device("shell", "vlcm list --app-id " + COMPONENT))

def preflight():
    devices = command("vega", "exec", "vda", "devices").splitlines()
    if [r.split() for r in devices if r.strip() and not r.startswith("List of devices")] != [[SERIAL, "device"]]:
        raise ValueError("Unexpected device inventory")
    info = json.loads(command("vega", "device", "info", "--device", SERIAL))
    expected = dict(simulated=True, os="vega", profile="tv", architecture="aarch64", deviceName=SERIAL)
    if any(info.get(k) != v for k, v in expected.items()):
        raise ValueError("Unexpected device identity")
    inventory = {l.strip() for l in device("shell", "vpm list packages").splitlines()}
    if not {PACKAGE, "com.manantra.immichvegatv"} <= inventory:
        raise ValueError("Expected diagnostic and main package")
    if command("sysctl", "-n", "kern.memorystatus_vm_pressure_level") != "1":
        raise ValueError("Host memory pressure not normal")
    for line in command("ps", "-axo", "pid=,command=").splitlines():
        if re.match(r"^\s*\d+\s+(?:\S*/)?perf memory-monitor(?:\s|$)", line):
            raise ValueError("Another memory monitor already running")
    return state()

def parse_markers(log, pid):
    pattern = re.compile(r"'IMMICH_OFFLINE_NAV', '([^']+)'")
    return [m.group(1) for line in log.splitlines()
            if f"{PACKAGE}[{pid}]" in line and (m := pattern.search(line))]

def audit_pair(markers, account):
    expected = [f"AUDITED CLOSE {account} {AUDIT[account]}", f"CLOSED {account}"]
    if [m for m in markers if m.startswith(f"AUDITED CLOSE {account} ") or m == f"CLOSED {account}"] != expected:
        raise ValueError("Missing or unexpected audit count/order for " + account)
    if any(m.startswith("FAIL") for m in markers):
        raise ValueError("Fixture reported failure")
    return expected

def validate_phase(row, label, pid):
    if row["phase"] != label or type(row["pid"]) is not int or row["pid"] != pid:
        raise ValueError("Phase/PID mismatch")
    if type(row["samples"]) is not int or row["samples"] < 3:
        raise ValueError("Insufficient samples")
    for field in FIELDS:
        value = row[field]
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError("Invalid metric")

def guard(baseline, measured):
    if baseline <= 0 or measured - baseline > LIMIT_DELTA or measured > LIMIT_RATIO * baseline:
        raise ValueError("Diagnostic PSS guard exceeded")

def summarize_run(phases, pid, markers_a, markers_b):
    if type(pid) is not int or pid <= 0 or [r["phase"] for r in phases] != list(LABELS):
        raise ValueError("Incomplete or unexpected phases")
    audit_pair(markers_a, "A")
    audit_pair(markers_b, "B")
    base = phases[0]
    for label, row in zip(LABELS, phases):
        validate_phase(row, label, pid)
        guard(base["TOTAL_Pss"], row["TOTAL_Pss"])
    by_label = {r["phase"]: r for r in phases}
    return {
        "phase_samples": sum(r["samples"] for r in phases),
        "audited_responses": dict(AUDIT),
        "metrics": {field: {
            "baseline": base[field],
            "idle_a_early_delta": by_label["idle-a-15"][field] - base[field],
            "idle_a_late_delta": by_label["idle-a-45"][field] - base[field],
            "idle_b_early_delta": by_label["idle-b-15"][field] - base[field],
            "idle_b_late_delta": by_label["idle-b-45"][field] - base[field],
        } for field in FIELDS},
        "limitations": "Raw monitor units, operator-confirmed UI, single process, tiny synthetic images; no cache eviction or erasure proof."
    }

def run(output):
    pid, instance = preflight()
    output = Path(output).resolve()
    # Restrict output to a fresh directory directly beneath the local diagnostic root.
    local = (Path(__file__).resolve().parents[1] / ".vega-local").resolve()
    if output.parent != local or not output.name.startswith("offline-nav-profile-"):
        raise ValueError("Unexpected output directory")
    output.mkdir(mode=0o700, exist_ok=False)
    initial = parse_markers(device("shell", "loggingctl log -v " + PACKAGE), pid)
    if initial:
        raise ValueError("Fresh, unused diagnostic process required")
    evidence = []
    markers = {}
    def check():
        if state() != (pid, instance):
            raise ValueError("Changed process or foreground")
        if command("sysctl", "-n", "kern.memorystatus_vm_pressure_level") != "1":
            raise ValueError("Host memory pressure not normal")
    run_start = time.monotonic()
    with MemoryMonitor(output / "memory", component=COMPONENT) as monitor:
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            with monitor.lock:
                if sum(r["pid"] == pid for r in monitor.rows) >= 3:
                    break
            time.sleep(.2)
        else:
            raise ValueError("No matching memory samples")
        for label, instruction, delay in STEPS:
            print(label + ": " + instruction, flush=True)
            print("Type exact phase label within 90s after verifying the screen (anything else aborts): ", end="", flush=True)
            if not select.select([sys.stdin], [], [], 90)[0] or sys.stdin.readline().strip() != label:
                raise ValueError("Operator aborted")
            check()
            if label in ("closed-a", "closed-b"):
                account = label[-1].upper()
                observed = parse_markers(device("shell", "loggingctl log -v " + PACKAGE), pid)
                markers[account] = audit_pair(observed, account)
            if delay:
                until = time.monotonic() + delay
                while time.monotonic() < until:
                    time.sleep(min(2, max(0, until - time.monotonic())))
                    check()
            check()
            started = time.monotonic()
            monitor.phase(label, 5)
            check()
            row = monitor.phases[-1]
            validate_phase(row, label, pid)
            guard(monitor.phases[0]["TOTAL_Pss"], row["TOTAL_Pss"])
            evidence.append({"phase": label, "operator_confirmed": True,
                             "start_elapsed_seconds": started - run_start,
                             "end_elapsed_seconds": time.monotonic() - run_start})
            (output / "observations.json").write_text(json.dumps(evidence, indent=2))
    report = summarize_run(monitor.phases, pid, markers["A"], markers["B"])
    (output / "audit-markers.json").write_text(json.dumps(markers, indent=2))
    (output / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print(json.dumps(report, indent=2), flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--approved-runtime", action="store_true", required=True)
    run(parser.parse_args().output)
