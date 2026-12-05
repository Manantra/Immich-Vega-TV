#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Run the offline lifecycle diagnostic on the disposable ARM64 VVD only."""
from contextlib import ExitStack
import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import tomllib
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

def vda_args(*args):
    return ["vega","exec","vda","-s",SERIAL,*args]

def app_args(package,component):
    return ["vega","run-app",str(package),component,"--deviceId",SERIAL]

def validate_devices(devices,android_listing=None):
    if devices.count([SERIAL,"device"])!=1:
        raise RuntimeError("Only verified disposable Vega VVD allowed")
    extras=[row for row in devices if row!=[SERIAL,"device"]]
    if not extras:return
    # Admit only the independently identified local Android TV emulator.
    # All device-affecting commands in this runner are explicitly serial-bound.
    if len(extras)!=1 or len(extras[0])!=2 or extras[0]!=["emulator-5556","device"]:
        raise RuntimeError("Unexpected additional device")
    rows=[line.split() for line in (android_listing or "").splitlines()
          if line.split() and line.split()[0]=="emulator-5556"]
    if len(rows)!=1 or rows[0][1:2]!=["device"] or not {
        "product:sdk_google_atv64_arm64","model:sdk_google_atv64_arm64","device:emu64a"
    }.issubset(rows[0][2:]):
        raise RuntimeError("Additional device is not the known Android TV emulator")

def preflight_target(ports=()):
    attached=command("vega","exec","vda","devices").splitlines()
    devices=[line.split() for line in attached if line.strip() and not line.startswith("List of devices")]
    extras=[row for row in devices if row!=[SERIAL,"device"]]
    android=command("adb","devices","-l") if extras==[["emulator-5556","device"]] else None
    validate_devices(devices,android)
    if command(*vda_args("get-serialno"))!=SERIAL:
        raise RuntimeError("VDA serial mismatch")
    info=json.loads(device("info"))
    if info.get("simulated") is not True or info.get("profile")!="tv" or info.get("os")!="vega" or info.get("architecture")!="aarch64" or info.get("deviceName")!=SERIAL:
        raise RuntimeError("Only verified simulated ARM64 Vega TV allowed")
    installed=device("installed-apps").splitlines()
    if PROBE in installed or MAIN not in installed or LAUNCHER not in installed:
        raise RuntimeError("Unexpected installed application set")
    for port in ports:
        if device("is-port-forwarded","--port",port,"--forward","false")!="false":
            raise RuntimeError("Existing reverse mapping; refusing to replace it")

def state():
    rows = [line.split() for line in command(*vda_args("shell","vlcm list")).splitlines()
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

def verify_events(lines, response=False, managed=False, managed_session=False):
    messages = []
    for line in lines:
        match = re.search(r"'IMMICH_LIFECYCLE_PROBE', '([^']*)'", line)
        if not match:
            raise ValueError("Unexpected diagnostic log format")
        messages.append(match[1])
    if messages[:1] == ["READY"]:
        messages = messages[1:]
    if managed or managed_session:
        if len(messages)!=3 or messages[0]!="REQUEST STARTED" or messages[-1]!="ALL PASS":
            raise ValueError("Unexpected owned-worker events")
        prefix="SESSION CLOSED" if managed_session else "WORKER DESTROYED"
        match=re.fullmatch(prefix+r" background (\d+)ms",messages[1])
        if not match or int(match[1])>=1000:
            raise ValueError("Missing or slow worker destruction")
        return
    expected = (["REQUEST STARTED", "CANCEL ACCEPTED background", "PARTIAL DISCARDED", "ALL PASS"]
                if response else ["REQUEST STARTED", "CLOSED background", "CANCELLED AND DISPOSED", "ALL PASS"])
    if messages != expected:
        raise ValueError("Unexpected lifecycle event order")

def verify_identity(data, component):
    manifest = tomllib.loads(data)
    if (manifest["package"]["id"] != component.removesuffix(".main")
            or [item["id"] for item in manifest["components"]["interactive"]] != [component]):
        raise ValueError("Unexpected package identity")

def verify_diagnostic_identity(package):
    # The oldest probes lacked a separate identity check before installation.
    validation=command("vega","exec","vpt","validate",str(package),timeout=45)
    if "ABI validation passed" not in validation or "dlopen usage" in validation.lower():
        raise ValueError("Unexpected diagnostic package validation")
    contents=command("vega","exec","vpt","show-contents",str(package)).splitlines()
    if any(line.lower().endswith((".key",".p12",".pfx")) for line in contents):
        raise ValueError("Unexpected diagnostic credential asset")
    with tempfile.TemporaryDirectory() as tmp:
        manifest=Path(tmp)/"manifest.toml"
        command("vega","exec","vpt","dump",str(package),"manifest.toml","--dest-path",str(manifest))
        verify_identity(manifest.read_text(),PROBE)

def verify_session_packages(main_pkg, probe_pkg):
    """Fail closed before install: real library bytes, isolated trust asset."""
    fixture_ca = (ROOT / ".vega-local/session-response-tls/server.pem").read_bytes()
    if (fixture_ca.count(b"-----BEGIN CERTIFICATE-----") != 1
            or fixture_ca.count(b"-----END CERTIFICATE-----") != 1
            or b"PRIVATE KEY" in fixture_ca):
        raise ValueError("Unexpected fixture certificate")
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        for arch in ("aarch64", "armv7", "x86_64"):
            main = main_pkg.parent.parent / f"{arch}-release/immichvegatv_{arch}.vpkg"
            probe = probe_pkg.parent.parent / f"{arch}-release/sessionresponseprobe_{arch}.vpkg"
            lib = f"lib/{arch}/libImmichTransport.so"
            for package, label, component in ((main, "main", MAIN), (probe, "probe", PROBE)):
                validation = command("vega", "exec", "vpt", "validate", str(package), timeout=45)
                if "dlopen usage" in validation.lower():
                    raise ValueError("Unexpected dlopen warning")
                contents = command("vega", "exec", "vpt", "show-contents", str(package)).splitlines()
                if lib not in contents or "assets/immich-public-ca.pem" not in contents:
                    raise ValueError("Missing native session library or CA")
                if any("ImmichTransportProbe" in line or line.lower().endswith((".key", ".p12", ".pfx"))
                       for line in contents):
                    raise ValueError("Unexpected diagnostic library or credential asset")
                if [line for line in contents if line.lower().endswith((".pem", ".crt", ".cer"))] != ["assets/immich-public-ca.pem"]:
                    raise ValueError("Unexpected certificate assets")
                for member, suffix in (("manifest.toml","toml"), (lib,"so"), ("assets/immich-public-ca.pem","pem")):
                    command("vega", "exec", "vpt", "dump", str(package), member,
                            "--dest-path", str(root / f"{arch}-{label}.{suffix}"))
                verify_identity((root / f"{arch}-{label}.toml").read_text(), component)
            command(sys.executable, str(ROOT / "scripts/stage-public-ca.py"), str(root / f"{arch}-main.pem"))
            if (root / f"{arch}-probe.pem").read_bytes() != fixture_ca:
                raise ValueError("Fixture CA mismatch")
            if (root / f"{arch}-main.so").read_bytes() != (root / f"{arch}-probe.so").read_bytes():
                raise ValueError("Native module differs from main app")
            print(f"PASS: {arch} package identities, identical session module and isolated CA assets", flush=True)

def verify_managed_packages(managed_session=False, managed_adapter=False, managed_image=False, managed_formats=False, managed_memory=False, managed_bridge=False, managed_split=False, managed_split_memory=False, managed_file=False, managed_recovery=False, managed_recovery_fixture=False, managed_long_file=False, managed_small_file=False, managed_file_adapter=False, managed_file_viewer=False, managed_scoped=False, managed_scoped_gallery=False, managed_scoped_navigation=False, managed_scoped_long_gallery=False, managed_scoped_ownership=False, managed_scoped_focus=False, managed_scoped_thumbnail=False, managed_scoped_resize=False):
    project_name="CaresManagedScopedResizeProbe" if managed_scoped_resize else "CaresManagedScopedThumbnailProbe" if managed_scoped_thumbnail else "CaresManagedScopedFocusProbe" if managed_scoped_focus else "CaresManagedScopedOwnershipProbe" if managed_scoped_ownership else "CaresManagedScopedLongGalleryProbe" if managed_scoped_long_gallery else "CaresManagedScopedNavigationProbe" if managed_scoped_navigation else "CaresManagedScopedGalleryProbe" if managed_scoped_gallery else "CaresManagedScopedProbe" if managed_scoped else "CaresManagedFileViewerProbe" if managed_file_viewer else "CaresManagedFileAdapterProbe" if managed_file_adapter else "CaresManagedSmallFileProbe" if managed_small_file else "CaresManagedLongFileProbe" if managed_long_file else "CaresManagedRecoveryFixtureProbe" if managed_recovery_fixture else "CaresManagedRecoveryProbe" if managed_recovery else "CaresManagedFileProbe" if managed_file else "CaresManagedSplitMemoryProbe" if managed_split_memory else "CaresManagedSplitProbe" if managed_split else "CaresManagedBridgeProbe" if managed_bridge else "CaresManagedMemoryProbe" if managed_memory else "CaresManagedFormatsProbe" if managed_formats else "CaresManagedImageProbe" if managed_image else "CaresManagedAdapterProbe" if managed_adapter else "CaresManagedSessionProbe" if managed_session else "CaresManagedProbe"
    module_name="CaresManagedScopedTransportProbe" if managed_scoped or managed_scoped_gallery or managed_scoped_navigation or managed_scoped_long_gallery or managed_scoped_ownership or managed_scoped_focus or managed_scoped_thumbnail or managed_scoped_resize else "CaresManagedRecoveryFixtureTransportProbe" if managed_recovery_fixture else "CaresManagedRecoveryTransportProbe" if managed_recovery or managed_long_file or managed_small_file or managed_file_adapter or managed_file_viewer else "CaresManagedFileTransportProbe" if managed_file else "CaresManagedSplitTransportProbe" if managed_split or managed_split_memory else "CaresManagedBridgeTransportProbe" if managed_bridge else "CaresManagedFormatsTransportProbe" if managed_formats else "CaresManagedImageTransportProbe" if managed_image else "CaresManagedAdapterTransportProbe" if managed_adapter else "CaresManagedSessionTransportProbe" if managed_session else "CaresManagedTransportProbe"
    tls_name="cares-managed-formats-tls" if managed_formats else "cares-managed-image-tls" if managed_image else "cares-managed-adapter-tls" if managed_adapter else "cares-managed-session-tls" if managed_session else "cares-managed-tls"
    project=ROOT/".vega-local"/project_name
    module=ROOT/".vega-local"/module_name
    cert=(ROOT/".vega-local"/tls_name/"server.pem").read_bytes()
    if cert.count(b"-----BEGIN CERTIFICATE-----")!=1 or cert.count(b"-----END CERTIFICATE-----")!=1 or b"PRIVATE KEY" in cert:
        raise ValueError("Unexpected fixture certificate")
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for arch in ("aarch64","armv7","x86_64"):
            pkg=project/f"build/{arch}-release/{project_name.lower()}_{arch}.vpkg"
            lib=f"lib/{arch}/libImmichTransportProbe.so"
            asset="assets/transport-probe-ca.pem"
            validation=command("vega","exec","vpt","validate",str(pkg),timeout=45)
            if "ABI validation passed" not in validation or "dlopen usage" in validation.lower():
                raise ValueError("Unexpected package validation")
            contents=command("vega","exec","vpt","show-contents",str(pkg)).splitlines()
            if lib not in contents or any("libImmichTransport.so" in line or line.lower().endswith((".key",".p12",".pfx")) for line in contents):
                raise ValueError("Unexpected library or key asset")
            if {line for line in contents if line.lower().endswith((".pem",".crt",".cer"))}!={asset}:
                raise ValueError("Unexpected certificate assets")
            for member,name in (("manifest.toml","manifest.toml"),(lib,"module.so"),(asset,"fixture.pem")):
                destination=root/name
                destination.unlink(missing_ok=True)
                command("vega","exec","vpt","dump",str(pkg),member,"--dest-path",str(destination))
            verify_identity((root/"manifest.toml").read_text(),PROBE)
            if (root/"module.so").read_bytes()!=(module/f"build/{arch}-release/lib/libImmichTransportProbe.so").read_bytes():
                raise ValueError("Module bytes mismatch")
            if (root/"fixture.pem").read_bytes()!=cert:
                raise ValueError("Fixture CA mismatch")
            print("PASS",arch,"owned-worker package and isolated CA",flush=True)

def terminate_during_response(fixture_log, initial_pid):
    from vega_response_cancel_fixture import read_events, verify_partial, verify_termination
    pids = []
    pid = initial_pid
    for cycle in range(2):
        if pid in pids:
            raise RuntimeError("Expected a fresh process for termination control")
        pids.append(pid)
        time.sleep(5)
        if state() != (pid, "VISIBLE"):
            raise RuntimeError("Probe lost foreground before input")
        keypress = subprocess.Popen(
            vda_args("shell","inputd-cli button_press KEY_ENTER"),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            until(lambda: fixture_log.read_text().count('"event": "start"') == cycle + 1,
                  8, "No partial HTTP response observed")
            started = time.monotonic()
            print(device("terminate-app", "--appName", PROBE), flush=True)
            until(lambda: state() is None and PROBE not in device("running-apps").splitlines(),
                  10, "Probe still running after terminate-app", .2)
            print(f"PASS: terminated PID {pid}; command and observation {time.monotonic()-started:.3f}s", flush=True)
            until(lambda: fixture_log.read_text().count('"event": "closed"') == cycle + 1,
                  8, "No peer closure observed")
            events = read_events(fixture_log)
            if len(events) != (cycle + 1) * 2:
                raise RuntimeError("Unexpected request after process termination")
            verify_partial(events[cycle*2], events[cycle*2+1])
            print("Peer closure seconds", events[-1]["elapsed"], flush=True)
        finally:
            stop(keypress)
        if cycle == 0:
            device("launch-app", "--appName", PROBE)
            pid = until(lambda: s[0] if (s := state()) and s[1] == "VISIBLE" and s[0] not in pids else None,
                        15, "No fresh process after termination", .2)
            print("PASS: fresh probe process", pid, flush=True)
    verify_termination(fixture_log)
    # Logs can be dropped on process death; they are evidence, not a destructor trace.
    print("PASS: process termination controls; module destructor not independently observed", flush=True)

def run(output, response=False, session_response=False, terminate=False, managed=False, managed_session=False, managed_adapter=False, managed_image=False, managed_formats=False, managed_split=False, *, allow_main_reinstall=False, restore_package=None, restore_sha256=None):
    # Local import avoids a dependency cycle with the package verifier.
    from verified_main_restore import verify_restore, restore_main, check_mapping_absent
    if not allow_main_reinstall:
        raise ValueError("Diagnostic test requires approval for possible main-app reinstall")
    main_pkg=verify_restore(restore_package,restore_sha256)
    managed_formats = managed_formats or managed_split
    managed_image = managed_image or managed_formats
    managed_adapter = managed_adapter or managed_image
    managed_session = managed_session or managed_adapter
    managed = managed or managed_session
    if terminate:
        session_response = True
    port = "18786" if response or session_response or managed else PORT
    preflight_target((port,))
    probe_pkg = ROOT / ".vega-local/NetworkProbe/build/aarch64-release/immichnetworkprobe_aarch64.vpkg"
    fixture_command = [sys.executable, "-u", str(ROOT / "tests/vega_cancel_fixture.py"), "serve", "--observe-start"]
    if response:
        probe_pkg = ROOT / ".vega-local/ResponseCancelProbe/build/aarch64-release/responsecancelprobe_aarch64.vpkg"
        fixture_command = [sys.executable, "-u", str(ROOT / "tests/vega_response_cancel_fixture.py"),
                           "serve", str(ROOT / ".vega-local/response-cancel-tls")]
    if session_response:
        probe_pkg = ROOT / ".vega-local/SessionResponseProbe/build/aarch64-release/sessionresponseprobe_aarch64.vpkg"
        fixture_command = [sys.executable, "-u", str(ROOT / "tests/vega_response_cancel_fixture.py"),
                           "serve", str(ROOT / ".vega-local/session-response-tls")]
    if managed:
        project="CaresManagedSplitProbe" if managed_split else "CaresManagedFormatsProbe" if managed_formats else "CaresManagedImageProbe" if managed_image else "CaresManagedAdapterProbe" if managed_adapter else "CaresManagedSessionProbe" if managed_session else "CaresManagedProbe"
        tls="cares-managed-formats-tls" if managed_formats else "cares-managed-image-tls" if managed_image else "cares-managed-adapter-tls" if managed_adapter else "cares-managed-session-tls" if managed_session else "cares-managed-tls"
        probe_pkg=ROOT/".vega-local"/project/f"build/aarch64-release/{project.lower()}_aarch64.vpkg"
        fixture_command=[sys.executable,"-u",str(ROOT/("tests/vega_managed_formats_fixture.py" if managed_formats else "tests/vega_managed_image_fixture.py" if managed_image else "tests/vega_response_cancel_fixture.py")),
                         "serve",str(ROOT/".vega-local"/tls)]
    if not main_pkg.is_file() or not probe_pkg.is_file():
        raise RuntimeError("Required local release package missing")
    verify_diagnostic_identity(probe_pkg)
    if session_response:
        verify_session_packages(main_pkg, probe_pkg)
    if managed:
        verify_managed_packages(managed_session, managed_adapter, managed_image, managed_formats, managed_split=managed_split)
    output.mkdir(parents=True, exist_ok=False)
    (output/"restore-sha256.txt").write_text(restore_sha256+"\n")
    fixture_log = output / "fixture.log"
    log = output / "device.log"
    server = stream = keypress = None
    memory_stack = ExitStack()
    monitor = None
    owns_mapping = install_attempted = False
    try:
        with fixture_log.open("w") as out:
            server = subprocess.Popen(fixture_command, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        until(lambda: fixture_log.read_text().startswith("READY\n"), 5, "Fixture not ready")
        device("start-port-forwarding", "--port", port, "--forward", "false")
        owns_mapping = True
        with log.open("w") as out:
            stream = subprocess.Popen(vda_args("shell","loggingctl log -f -v com.manantra.immichvegatv.netprobe"),
                                      stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        time.sleep(1)
        install_attempted = True
        print(command(*app_args(probe_pkg,PROBE),timeout=45), flush=True)
        initial = until(lambda: (s if (s := state()) and s[1] == "VISIBLE" else None),
                        15, "Probe not visible", .2)
        pid = initial[0]
        print("Probe PID", pid, flush=True)
        if terminate:
            terminate_during_response(fixture_log, pid)
            return
        def events():
            return [line for line in log.read_text(errors="replace").splitlines()
                    if f"com.manantra.immichvegatv.netprobe[{pid}]" in line and "IMMICH_LIFECYCLE_PROBE" in line]
        if managed_formats:
            from vvd_memory_monitor import MemoryMonitor
            monitor=memory_stack.enter_context(MemoryMonitor(output/"memory",component=PROBE))
            def monitor_ready():
                with monitor.lock:
                    return sum(row["pid"]==pid for row in monitor.rows)>=3
            until(monitor_ready,35,"Memory monitor did not produce same-PID samples",.2)
            print("PASS: memory monitor ready before input",flush=True)
        # Early startup logs can be dropped on this VVD. Require LCM visibility
        # and a real fixture handshake instead of treating a missing READY log
        # as proof of startup failure.
        time.sleep(5)
        if state() != (pid, "VISIBLE"):
            raise RuntimeError("Probe lost foreground before input")
        keypress = subprocess.Popen(vda_args("shell","inputd-cli button_press KEY_ENTER"),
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
        if managed:
            until(lambda: '"event": "closed"' in fixture_log.read_text(),5,"No peer end before warm return",.1)
            if managed_session:
                until(lambda: any("'SESSION CLOSED background " in line for line in events()),
                      5,"No session closure before warm return",.1)
            if state()!=(pid,"NOT_VISIBLE"):
                raise RuntimeError("Probe lost background before peer end")
        else:
            time.sleep(1)
        command(*vda_args("shell","vmsgr send orpheus://"+PROBE))
        until(lambda: state() == (pid, "VISIBLE"), 10, "No same-PID foreground", .2)
        print("PASS: same PID warm return", flush=True)
        if managed_formats:
            from vega_managed_formats_fixture import verify_memory_labels
            def memory_labels():
                return [m.group(1) for line in log.read_text(errors="replace").splitlines()
                        if f"com.manantra.immichvegatv.netprobe[{pid}]" in line
                        and (m:=re.search(r"'IMMICH_MEMORY_PHASE', '([^']*)'",line))]
            labels=["baseline","png","jpeg","webp","cleared"]
            measured=[]
            for index,label in enumerate(labels):
                until(lambda: len(memory_labels())>index,25,"No memory phase "+label,.1)
                current=memory_labels()
                allowed=(label,label+"-failed") if label in ("png","jpeg","webp") else (label,)
                if current[:-1]!=measured or current[-1] not in allowed or state()!=(pid,"VISIBLE"):
                    raise RuntimeError("Unexpected memory phase or PID")
                measured.append(current[-1])
                monitor.phase(measured[-1],5)
                if memory_labels()!=measured or monitor.phases[-1]["pid"]!=pid or state()!=(pid,"VISIBLE"):
                    raise RuntimeError("Memory sample crossed phase or PID")
            memory_stack.close()
            print("PASS: same-PID scoped Vega memory samples (not a renderer verdict)",flush=True)
        until(lambda: any("'ALL PASS'" in line or "'FAIL " in line for line in events()),
              45 if managed_image else 20, "No terminal probe result", .2)
        observed = events()
        print("\n".join(observed), flush=True)
        if managed_formats:
            print("\n".join(line for line in log.read_text(errors="replace").splitlines()
                  if f"com.manantra.immichvegatv.netprobe[{pid}]" in line and "IMMICH_RENDER_RESULT" in line),flush=True)
            from vega_managed_formats_fixture import verify
            verify(fixture_log,ROOT/".vega-local"/tls)
            verify_memory_labels(memory_labels())
        verify_events(observed, response, managed, managed_session)
        if managed_formats:
            pass
        elif managed_image:
            from vega_managed_image_fixture import verify
            verify(fixture_log)
        elif response or session_response or managed:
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
        cleanup("memory monitor", memory_stack.close)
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
            cleanup("restore main", lambda: restore_main(main_pkg,restore_sha256))
        if owns_mapping:cleanup("mapping absence",lambda:check_mapping_absent(port))
        if errors:
            raise RuntimeError("Cleanup incomplete: " + "; ".join(errors))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--response", action="store_true")
    mode.add_argument("--session-response", action="store_true")
    mode.add_argument("--terminate", action="store_true")
    mode.add_argument("--managed", action="store_true")
    mode.add_argument("--managed-session", action="store_true")
    mode.add_argument("--managed-adapter", action="store_true")
    mode.add_argument("--managed-image", action="store_true")
    mode.add_argument("--managed-formats", action="store_true")
    mode.add_argument("--managed-split", action="store_true")
    from verified_main_restore import add_restore_arguments
    add_restore_arguments(parser)
    args = parser.parse_args()
    run(args.output.resolve(), args.response, args.session_response, args.terminate, args.managed, args.managed_session, args.managed_adapter, args.managed_image, args.managed_formats, args.managed_split, allow_main_reinstall=args.allow_main_reinstall, restore_package=args.restore_package, restore_sha256=args.restore_sha256)
