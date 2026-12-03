#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Separate resolver diagnostic. Uses only one disposable simulated TV."""
import argparse
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from run_native_lifecycle_probe import ROOT, MAIN, PROBE, SERIAL, LAUNCHER, command, device, state, until, stop, verify_identity
from vega_https_probe_server import verify

def preflight(dns=False):
    ports = ("18790",) if dns else ("18783","18784","18785")
    attached = command("vega", "exec", "vda", "devices").splitlines()
    if [line.split() for line in attached if line.strip() and not line.startswith("List of devices")] != [[SERIAL,"device"]]:
        raise RuntimeError("Require one disposable emulator")
    info = json.loads(device("info"))
    if info.get("simulated") is not True or info.get("profile") != "tv":
        raise RuntimeError("Require simulated TV")
    installed = device("installed-apps").splitlines()
    if PROBE in installed or MAIN not in installed or (dns and LAUNCHER not in installed):
        raise RuntimeError("Unexpected installed application set")
    for port in ports:
        if device("is-port-forwarded","--port",port,"--forward","false") != "false":
            raise RuntimeError("Existing mapping")
    probe = ROOT / (".vega-local/CaresDnsProbe" if dns else ".vega-local/CaresNetworkProbe")
    project_name = "caresdnsprobe" if dns else "caresnetworkprobe"
    module = ROOT / (".vega-local/CaresDnsTransportProbe" if dns else ".vega-local/CaresTransportProbe")
    tls = ROOT / ".vega-local/cares-vega-tls"
    main = ROOT / ".vega-local/ImmichVegaTV/build/aarch64-release/immichvegatv_aarch64.vpkg"
    if not main.is_file():
        raise RuntimeError("Main restore package missing")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for arch in ("aarch64","armv7","x86_64"):
            pkg = probe / f"build/{arch}-release/{project_name}_{arch}.vpkg"
            lib = f"lib/{arch}/libImmichTransportProbe.so"
            contents = command("vega","exec","vpt","show-contents",str(pkg)).splitlines()
            if lib not in contents or any("libImmichTransport.so" in line or line.lower().endswith((".key",".p12",".pfx")) for line in contents):
                raise RuntimeError("Unexpected native library or credential asset")
            expected_certs = {"assets/immich-public-ca.pem", "assets/transport-probe-ca.pem",
                              "assets/transport-probe-wrong-ca.pem"}
            if dns:
                expected_certs = set()
            if {line for line in contents if line.lower().endswith((".pem",".crt",".cer"))} != expected_certs:
                raise RuntimeError("Unexpected certificate assets")
            validation = command("vega","exec","vpt","validate",str(pkg),timeout=45)
            if "ABI validation passed" not in validation or "dlopen usage" in validation.lower():
                raise RuntimeError("ABI check failed")
            members = [("manifest.toml","manifest.toml"),(lib,"module.so")]
            if not dns:
                members += [("assets/immich-public-ca.pem","public.pem"),("assets/transport-probe-ca.pem","fixture.pem"),
                            ("assets/transport-probe-wrong-ca.pem","wrong.pem")]
            for member, filename in members:
                destination = root / filename
                destination.unlink(missing_ok=True)
                command("vega","exec","vpt","dump",str(pkg),member,"--dest-path",str(destination))
            verify_identity((root/"manifest.toml").read_text(), PROBE)
            if (root/"module.so").read_bytes() != (module/f"build/{arch}-release/lib/libImmichTransportProbe.so").read_bytes():
                raise RuntimeError("Module bytes mismatch")
            if not dns:
                command(sys.executable,str(ROOT/"scripts/stage-public-ca.py"),str(root/"public.pem"))
                for asset, name in (("transport-probe-ca.pem","fixture.pem"),("transport-probe-wrong-ca.pem","wrong.pem")):
                    data = (root/name).read_bytes()
                    if b"PRIVATE KEY" in data or data != (tls/asset).read_bytes():
                        raise RuntimeError("Invalid fixture CA asset")
            print("PASS",arch,"package, module and asset identity",flush=True)
    return main, probe/f"build/aarch64-release/{project_name}_aarch64.vpkg", tls, ports

def verify_dns_logs(lines):
    messages = []
    for line in lines:
        match = re.search(r"'CARES_DNS_PROBE', '([^']*)'", line)
        if not match:
            raise ValueError("Unexpected DNS diagnostic log format")
        messages.append(match[1])
    if messages != ["VERSION PASS", "DNS STARTED", "CANCEL ACCEPTED background",
                    "DNS CANCELLED AND DESTROYED", "ALL PASS"]:
        raise ValueError("Unexpected DNS diagnostic event sequence")

def run(output, dns=False):
    main, probe, tls, required_ports = preflight(dns)
    output.mkdir(parents=True,exist_ok=False)
    fixture_log, device_log = output/"fixture.log", output/"device.log"
    fixture = stream = keypress = None
    ports = []
    attempted = False
    try:
        with fixture_log.open("w") as out:
            fixture_args = ([sys.executable,"-u",str(ROOT/"tests/vega_dns_tcp_fixture.py"),"serve"] if dns else
                            [sys.executable,"-u",str(ROOT/"tests/vega_https_probe_server.py"),"serve",str(tls)])
            fixture = subprocess.Popen(fixture_args,
                                       stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        until(lambda: fixture_log.read_text().startswith("READY\n"),5,"Fixture did not bind")
        for port in required_ports:
            device("start-port-forwarding","--port",port,"--forward","false")
            ports.append(port)
        with device_log.open("w") as out:
            stream = subprocess.Popen(["vega","exec","vda","shell","loggingctl log -f -v com.manantra.immichvegatv.netprobe"],
                                      stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        attempted = True
        print(command("vega","run-app",str(probe),PROBE,timeout=45),flush=True)
        pid = until(lambda: s[0] if (s := state()) and s[1] == "VISIBLE" else None,15,"Probe not visible")
        time.sleep(5)
        if state() != (pid,"VISIBLE"):
            raise RuntimeError("Lost probe foreground")
        keypress = subprocess.Popen(["vega","exec","vda","shell","inputd-cli button_press KEY_ENTER"],
                                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        marker = "CARES_DNS_PROBE" if dns else "CARES_TRANSPORT_MATRIX"
        def events():
            return [line for line in device_log.read_text(errors="replace").splitlines()
                    if f"com.manantra.immichvegatv.netprobe[{pid}]" in line and marker in line]
        if dns:
            until(lambda: '"event": "stall"' in fixture_log.read_text(),8,"No actual stalled DNS query")
            print(device("launch-app","--appName",LAUNCHER),flush=True)
            until(lambda: state()==(pid,"NOT_VISIBLE"),10,"No same-PID background",.2)
            print("PASS: same PID background",pid,flush=True)
            # Require EOF before returning; the host fixture observes closure
            # while the original probe remains invisible.
            until(lambda: '"event": "closed"' in fixture_log.read_text(),5,"DNS connection not closed",.1)
            if state() != (pid,"NOT_VISIBLE"):
                raise RuntimeError("Probe lost background before peer closure")
            command("vega","exec","vda","shell","vmsgr send orpheus://"+PROBE)
            until(lambda: state()==(pid,"VISIBLE"),10,"No same-PID foreground",.2)
            print("PASS: same PID warm return",pid,flush=True)
            until(lambda: any("'ALL PASS'" in line or "'FAIL " in line for line in events()),20,"No terminal DNS log",.2)
            observed=events()
            print("\n".join(observed),flush=True)
            verify_dns_logs(observed)
            from vega_dns_tcp_fixture import verify as verify_dns
            verify_dns(fixture_log)
            print("PASS: actual c-ares TCP DNS background cancellation",flush=True)
            return
        until(lambda: any("MATRIX ALL PASS" in line or "'FAIL " in line for line in events()),75,"No terminal matrix log",.25)
        observed = events()
        print("\n".join(observed),flush=True)
        if not any("'MATRIX ALL PASS 48'" in line for line in observed) or any("'FAIL " in line for line in observed):
            raise RuntimeError("Matrix failed")
        verify(fixture_log)
        print("PASS: c-ares Vega matrix",flush=True)
    finally:
        errors = []
        def cleanup(label, action):
            try: action()
            except Exception as error: errors.append(label+": "+str(error))
        cleanup("input",lambda:stop(keypress))
        cleanup("log",lambda:stop(stream))
        if attempted:
            cleanup("terminate",lambda:device("terminate-app","--appName",PROBE) if PROBE in device("running-apps").splitlines() else None)
            cleanup("uninstall",lambda:device("uninstall-app","--appName",PROBE) if PROBE in device("installed-apps").splitlines() else None)
        cleanup("fixture",lambda:stop(fixture))
        for port in ports:
            cleanup("mapping "+port,lambda port=port:device("stop-port-forwarding","--port",port,"--forward","false"))
        if attempted:
            cleanup("main restore",lambda:print(command("vega","run-app",str(main),MAIN,timeout=45),flush=True))
        if errors:
            raise RuntimeError("Cleanup incomplete: "+"; ".join(errors))

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--dns",action="store_true")
    args=parser.parse_args()
    run(args.output.resolve(),args.dns)
