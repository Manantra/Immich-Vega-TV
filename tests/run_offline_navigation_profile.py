#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Offline account PSS observation, manual or exact-reference device input."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import subprocess
import select
import stat
import time
import threading
import signal

from vvd_memory_monitor import FIELDS, MemoryMonitor

PACKAGE = "com.manantra.immichofflinenavprofile4"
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

def visible_instance(text, visibility="VISIBLE"):
    rows = [r.split() for r in text.splitlines() if r.split() and r.split()[0] == COMPONENT]
    if len(rows) != 1 or len(rows[0]) < 5 or rows[0][4] != visibility:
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

EXPECTED_MARKERS = ("OPEN A", "AUDITED CLOSE A 13", "CLOSED A",
                    "OPEN B", "AUDITED CLOSE B 25", "CLOSED B")
PHASE_MARKER_COUNT = dict(baseline=0, **{
    "gallery-a": 1, "viewer-a": 1, "closed-a": 3,
    "idle-a-15": 3, "idle-a-45": 3, "gallery-b": 4,
    "viewer-b": 4, "gallery-b-return": 4, "closed-b": 6,
    "idle-b-15": 6, "idle-b-45": 6})

class AuditStream:
    """Collect only exact synthetic phase markers before they leave the log buffer."""
    def __init__(self, pid, output):
        self.pid = pid
        self.output = Path(output)
        self.markers = []
        self.error = None
        self.lock = threading.Lock()
        self.stopping = threading.Event()

    def accept(self, line):
        for marker in parse_markers(line, self.pid):
            with self.lock:
                if len(self.markers) >= len(EXPECTED_MARKERS) or marker != EXPECTED_MARKERS[len(self.markers)]:
                    self.error = "Unexpected audit stream marker"
                    return
                self.markers.append(marker)
                self.output.write_text(json.dumps(self.markers, indent=2))

    def read(self):
        buffer = b""
        try:
            while not self.stopping.is_set():
                if not select.select([self.proc.stdout], [], [], .25)[0]:
                    if self.proc.poll() is not None:
                        raise ValueError("Audit stream exited")
                    continue
                chunk = os.read(self.proc.stdout.fileno(), 16384)
                if not chunk:
                    raise ValueError("Audit stream ended")
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    if len(line) > 65536:
                        raise ValueError("Oversized audit log line")
                    self.accept(line.decode("utf-8", errors="replace"))
                if len(buffer) > 65536:
                    raise ValueError("Oversized audit log line")
        except Exception:
            if not self.stopping.is_set():
                with self.lock:
                    self.error = "Audit stream read failed"

    def __enter__(self):
        self.proc = subprocess.Popen(
            ["vega", "exec", "vda", "-s", SERIAL, "shell",
             "loggingctl log -f -v " + PACKAGE + " -P " + str(self.pid)],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()
        return self

    def snapshot(self):
        with self.lock:
            if self.error:
                raise ValueError(self.error)
            return list(self.markers)

    def verify(self, label, timeout=8):
        expected = list(EXPECTED_MARKERS[:PHASE_MARKER_COUNT[label]])
        deadline = time.monotonic() + timeout
        while True:
            observed = self.snapshot()
            if observed == expected:
                return observed
            if len(observed) > len(expected) or time.monotonic() >= deadline:
                raise ValueError("Missing or unexpected audit stream phase " + label)
            time.sleep(.1)

    def __exit__(self, typ, value, tb):
        self.stopping.set()
        if self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGTERM)
        try:
            self.proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            os.killpg(self.proc.pid, signal.SIGKILL)
            self.proc.wait(timeout=4)
        self.thread.join(timeout=3)
        self.proc.stdout.close()
        if typ is None:
            self.snapshot()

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
        "limitations": "Raw monitor units, confirmed UI checkpoints, single process, tiny synthetic images; no cache eviction or erasure proof."
    }

def read_confirmation(path, label):
    """No blocking terminal input; only a small private regular file is admitted."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return False
    try:
        st = os.fstat(fd)
        expected = (label + "\n").encode("ascii")
        if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid()
                or st.st_nlink != 1 or stat.S_IMODE(st.st_mode) != 0o600
                or st.st_size != len(expected)):
            raise ValueError("Invalid confirmation file")
        if os.read(fd, len(expected) + 1) != expected:
            raise ValueError("Wrong phase confirmation")
        return True
    finally:
        os.close(fd)

def confirm_phase(directory, label, timeout=180, health=lambda: None):
    path = directory / (label + ".ok")
    if os.path.lexists(path):
        raise ValueError("Confirmation existed before prompt")
    print("CONFIRM " + str(path), flush=True)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        health()
        if read_confirmation(path, label):
            return
        time.sleep(.25)
    raise ValueError("Operator confirmation deadline")

def run(output, reference_mode=False):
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
    confirmations = output / "confirmations"
    confirmations.mkdir(mode=0o700)
    evidence = []
    markers = {}
    def check():
        if state() != (pid, instance):
            raise ValueError("Changed process or foreground")
        if command("sysctl", "-n", "kern.memorystatus_vm_pressure_level") != "1":
            raise ValueError("Host memory pressure not normal")
    run_start = time.monotonic()
    with AuditStream(pid, output / "stream-markers.json") as stream, MemoryMonitor(output / "memory", component=COMPONENT) as monitor:
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            with monitor.lock:
                if sum(r["pid"] == pid for r in monitor.rows) >= 3:
                    break
            time.sleep(.2)
        else:
            raise ValueError("No matching memory samples")
        def health():
            stream.snapshot()
            if monitor.process.poll() is not None:
                raise ValueError("Memory monitor exited")
            if time.monotonic() > run_start + 1800:
                raise ValueError("Overall observation deadline")
        def lifecycle():
            check()
            device("shell", "vlcm trigger-app background --inst " + str(instance))
            try:
                until = time.monotonic() + 10
                while time.monotonic() < until:
                    health()
                    raw = device("shell", "vlcm list --app-id " + COMPONENT)
                    try:
                        actual = visible_instance(raw, "NOT_VISIBLE")
                    except ValueError:
                        time.sleep(.25)
                        continue
                    if actual != (pid, instance):
                        raise ValueError("Changed background instance")
                    break
                else:
                    raise ValueError("Background transition not confirmed")
                time.sleep(2)
            finally:
                # Restore only if this exact instance is still backgrounded.
                raw = device("shell", "vlcm list --app-id " + COMPONENT)
                if visible_instance(raw, "NOT_VISIBLE") != (pid, instance):
                    raise ValueError("Refusing foreground of changed instance")
                device("shell", "vlcm trigger-app foreground --inst " + str(instance))
            until = time.monotonic() + 10
            while time.monotonic() < until:
                health()
                try:
                    check()
                    return
                except ValueError:
                    time.sleep(.25)
            raise ValueError("Foreground transition not confirmed")
        reference = None
        if reference_mode:
            from offline_navigation_reference import ReferenceDriver
            reference = ReferenceDriver(output / "frames", command, device, check, lifecycle, health)
        for label, instruction, delay in STEPS:
            print(label + ": " + instruction, flush=True)
            if reference:
                reference.advance(label)
            else:
                confirm_phase(confirmations, label, health=health)
            check()
            observed = stream.verify(label)
            if label in ("closed-a", "closed-b"):
                account = label[-1].upper()
                markers[account] = audit_pair(observed, account)
            if delay:
                until = time.monotonic() + delay
                while time.monotonic() < until:
                    time.sleep(min(2, max(0, until - time.monotonic())))
                    health()
                    check()
            check()
            if reference and delay:
                reference.capture(label, "after-wait")
            started = time.monotonic()
            monitor.phase(label, 5)
            check()
            stream.verify(label, timeout=0)
            if reference:
                reference.capture(label, "after")
            row = monitor.phases[-1]
            validate_phase(row, label, pid)
            guard(monitor.phases[0]["TOTAL_Pss"], row["TOTAL_Pss"])
            evidence.append({"phase": label, "operator_confirmed": not reference_mode,
                             "exact_reference_confirmed": reference_mode,
                             "start_elapsed_seconds": started - run_start,
                             "end_elapsed_seconds": time.monotonic() - run_start})
            (output / "observations.json").write_text(json.dumps(evidence, indent=2))
    report = summarize_run(monitor.phases, pid, markers["A"], markers["B"])
    report["screen_admission"] = "exact prior reference PNG before/after each phase" if reference_mode else "operator-confirmed"
    (output / "audit-markers.json").write_text(json.dumps(markers, indent=2))
    (output / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print(json.dumps(report, indent=2), flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--approved-runtime", action="store_true", required=True)
    parser.add_argument("--exact-reference", action="store_true")
    args = parser.parse_args()
    run(args.output, args.exact_reference)
