#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Run the offline lifecycle diagnostic on the disposable ARM64 VVD only."""
import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
MAIN = "com.manantra.immichvegatv.main"
PROBE = "com.manantra.immichvegatv.netprobe.main"
LAUNCHER = "com.amazon.keplerlauncherapp.main"
SERIAL = "emulator-5554"
PORT = "18788"

def command(*args, timeout=15):
    return subprocess.check_output(args, text=True, timeout=timeout).strip()

def device(*args):
    return command("vega", "device", *args, "--device", SERIAL)

def state():
    rows = [line.split() for line in command("vega", "exec", "vda", "shell", "vlcm list").splitlines()
            if line.split() and line.split()[0] == PROBE]
    if len(rows) == 1 and len(rows[0]) >= 5:
        return int(rows[0][2]), rows[0][4]
    return None

def until(check, timeout, description, interval=0.05):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = check()
        if value:
            return value
        time.sleep(interval)
    raise RuntimeError(description)

def stop(process):
    if process is None or process.poll() is not None:
        return
    # The SDK CLI uses multiple wrapper processes. Each owned subprocess is
    # launched in its own session so stopping the wrapper alone cannot leak
    # a vda log stream.
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()


def verify_fixture(path):
    lines = path.read_text().splitlines()
    if not lines or lines[0] != "READY":
        raise ValueError("Fixture did not bind")
    events = [json.loads(line) for line in lines[1:]]
    if events != [
        {"event": "start", "tls_handshake": True},
        {"tls_handshake": True, "credential_present": False, "closed": True},
    ]:
        raise ValueError("Unexpected handshake observations")
    print("PASS: one terminated TLS handshake; no synthetic key", flush=True)

def verify_events(lines, response=False):
    messages = []
    for line in lines:
        match = re.search(r"'IMMICH_LIFECYCLE_PROBE', '([^']*)'", line)
        if not match:
            raise ValueError("Unexpected diagnostic log format")
        messages.append(match[1])
    if messages[:1] == ["READY"]:
        messages = messages[1:]
    expected = (["REQUEST STARTED", "CANCEL ACCEPTED background", "PARTIAL DISCARDED", "ALL PASS"]
                if response else ["REQUEST STARTED", "CLOSED background", "CANCELLED AND DISPOSED", "ALL PASS"])
    if messages != expected:
        raise ValueError("Unexpected lifecycle event order")

def run(output, response=False):
    port = "18786" if response else PORT
    attached = command("vega", "exec", "vda", "devices").splitlines()
    devices = [line.split() for line in attached if line.strip() and not line.startswith("List of devices")]
    if devices != [[SERIAL, "device"]]:
        raise RuntimeError("Expected only the disposable emulator-5554")
    info = json.loads(device("info"))
    if info.get("simulated") is not True or info.get("profile") != "tv":
        raise RuntimeError("Only a simulated TV is permitted")
    installed = device("installed-apps").splitlines()
    if PROBE in installed or MAIN not in installed or LAUNCHER not in installed:
        raise RuntimeError("Unexpected installed application set")
    if device("is-port-forwarded", "--port", port, "--forward", "false") != "false":
        raise RuntimeError("Existing reverse mapping; refusing to replace it")
    main_pkg = ROOT / ".vega-local/ImmichVegaTV/build/aarch64-release/immichvegatv_aarch64.vpkg"
    probe_pkg = ROOT / ".vega-local/NetworkProbe/build/aarch64-release/immichnetworkprobe_aarch64.vpkg"
    fixture_command = [sys.executable, "-u", str(ROOT / "tests/vega_cancel_fixture.py"), "serve", "--observe-start"]
    if response:
        probe_pkg = ROOT / ".vega-local/ResponseCancelProbe/build/aarch64-release/responsecancelprobe_aarch64.vpkg"
        fixture_command = [sys.executable, "-u", str(ROOT / "tests/vega_response_cancel_fixture.py"),
                           "serve", str(ROOT / ".vega-local/response-cancel-tls")]
    if not main_pkg.is_file() or not probe_pkg.is_file():
        raise RuntimeError("Required local release package missing")
    output.mkdir(parents=True, exist_ok=False)
    fixture_log = output / "fixture.log"
    log = output / "device.log"
    server = stream = keypress = None
    owns_mapping = install_attempted = False
    try:
        with fixture_log.open("w") as out:
            server = subprocess.Popen(fixture_command, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        until(lambda: fixture_log.read_text().startswith("READY\n"), 5, "Fixture not ready")
        device("start-port-forwarding", "--port", port, "--forward", "false")
        owns_mapping = True
        with log.open("w") as out:
            stream = subprocess.Popen(["vega", "exec", "vda", "shell",
                                      "loggingctl log -f -v com.manantra.immichvegatv.netprobe"],
                                      stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        time.sleep(1)
        install_attempted = True
        print(command("vega", "run-app", str(probe_pkg), PROBE, timeout=45), flush=True)
        initial = until(lambda: (s if (s := state()) and s[1] == "VISIBLE" else None),
                        15, "Probe not visible", .2)
        pid = initial[0]
        print("Probe PID", pid, flush=True)
        def events():
            return [line for line in log.read_text(errors="replace").splitlines()
                    if f"com.manantra.immichvegatv.netprobe[{pid}]" in line and "IMMICH_LIFECYCLE_PROBE" in line]
        # Early startup logs can be dropped on this VVD. Require LCM visibility
        # and a real fixture handshake instead of treating a missing READY log
        # as proof of startup failure.
        time.sleep(5)
        if state() != (pid, "VISIBLE"):
            raise RuntimeError("Probe lost foreground before input")
        keypress = subprocess.Popen(["vega", "exec", "vda", "shell", "inputd-cli button_press KEY_ENTER"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        until(lambda: '"event": "start"' in fixture_log.read_text(), 8, "No TLS fixture start observed")
        started = time.monotonic()
        # Start background transition at the independent fixture marker:
        # TLS ClientHello, or first partial HTTP body write in response mode.
        # Both native deadlines are unchanged.
        print(device("launch-app", "--appName", LAUNCHER), flush=True)
        print("Launcher command returned after", round(time.monotonic()-started,3), "s", flush=True)
        until(lambda: state() == (pid, "NOT_VISIBLE"), 10, "No same-PID background", .2)
        print("PASS: same PID background", flush=True)
        time.sleep(1)
        command("vega", "exec", "vda", "shell", "vmsgr send orpheus://" + PROBE)
        until(lambda: state() == (pid, "VISIBLE"), 10, "No same-PID foreground", .2)
        print("PASS: same PID warm return", flush=True)
        until(lambda: any("'ALL PASS'" in line or "'FAIL " in line for line in events()),
              20, "No terminal probe result", .2)
        observed = events()
        print("\n".join(observed), flush=True)
        verify_events(observed, response)
        if response:
            from vega_response_cancel_fixture import verify
            verify(fixture_log)
        else:
            verify_fixture(fixture_log)
        print("PASS: actual native lifecycle cancellation", flush=True)
    finally:
        # Cleanup operations must not be skipped if an earlier operation fails.
        errors = []
        def cleanup(label, action):
            try:
                action()
            except Exception as error:
                errors.append(label + ": " + str(error))
        cleanup("input process", lambda: stop(keypress))
        cleanup("log stream", lambda: stop(stream))
        if install_attempted:
            def terminate_probe():
                if PROBE in device("running-apps").splitlines():
                    device("terminate-app", "--appName", PROBE)
            def uninstall_probe():
                if PROBE in device("installed-apps").splitlines():
                    device("uninstall-app", "--appName", PROBE)
            cleanup("terminate probe", terminate_probe)
            cleanup("uninstall probe", uninstall_probe)
        cleanup("fixture", lambda: stop(server))
        if owns_mapping:
            cleanup("reverse mapping", lambda: device("stop-port-forwarding", "--port", port, "--forward", "false"))
        if install_attempted:
            cleanup("restore main", lambda: print(command("vega", "run-app", str(main_pkg), MAIN, timeout=45), flush=True))
        if errors:
            raise RuntimeError("Cleanup incomplete: " + "; ".join(errors))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--response", action="store_true")
    args = parser.parse_args()
    run(args.output.resolve(), args.response)
