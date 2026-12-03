#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Separate resolver diagnostic. Uses only one disposable simulated TV."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from run_native_lifecycle_probe import ROOT, MAIN, PROBE, SERIAL, command, device, state, until, stop, verify_identity
from vega_https_probe_server import verify

def preflight():
    attached = command("vega", "exec", "vda", "devices").splitlines()
    if [line.split() for line in attached if line.strip() and not line.startswith("List of devices")] != [[SERIAL,"device"]]:
        raise RuntimeError("Require one disposable emulator")
    info = json.loads(device("info"))
    if info.get("simulated") is not True or info.get("profile") != "tv":
        raise RuntimeError("Require simulated TV")
    installed = device("installed-apps").splitlines()
    if PROBE in installed or MAIN not in installed:
        raise RuntimeError("Unexpected installed application set")
    for port in ("18783","18784","18785"):
        if device("is-port-forwarded","--port",port,"--forward","false") != "false":
            raise RuntimeError("Existing mapping")
    probe = ROOT / ".vega-local/CaresNetworkProbe"
    module = ROOT / ".vega-local/CaresTransportProbe"
    tls = ROOT / ".vega-local/cares-vega-tls"
    main = ROOT / ".vega-local/ImmichVegaTV/build/aarch64-release/immichvegatv_aarch64.vpkg"
    if not main.is_file():
        raise RuntimeError("Main restore package missing")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for arch in ("aarch64","armv7","x86_64"):
            pkg = probe / f"build/{arch}-release/caresnetworkprobe_{arch}.vpkg"
            lib = f"lib/{arch}/libImmichTransportProbe.so"
            contents = command("vega","exec","vpt","show-contents",str(pkg)).splitlines()
            if lib not in contents or any("libImmichTransport.so" in line or line.lower().endswith((".key",".p12",".pfx")) for line in contents):
                raise RuntimeError("Unexpected native library or credential asset")
            expected_certs = {"assets/immich-public-ca.pem", "assets/transport-probe-ca.pem",
                              "assets/transport-probe-wrong-ca.pem"}
            if {line for line in contents if line.lower().endswith((".pem",".crt",".cer"))} != expected_certs:
                raise RuntimeError("Unexpected certificate assets")
            validation = command("vega","exec","vpt","validate",str(pkg),timeout=45)
            if "ABI validation passed" not in validation or "dlopen usage" in validation.lower():
                raise RuntimeError("ABI check failed")
            for member, name in (("manifest.toml","manifest.toml"),(lib,"module.so"),
                 ("assets/immich-public-ca.pem","public.pem"),("assets/transport-probe-ca.pem","fixture.pem"),
                 ("assets/transport-probe-wrong-ca.pem","wrong.pem")):
                destination = root / name
                destination.unlink(missing_ok=True)
                command("vega","exec","vpt","dump",str(pkg),member,"--dest-path",str(destination))
            verify_identity((root/"manifest.toml").read_text(), PROBE)
            if (root/"module.so").read_bytes() != (module/f"build/{arch}-release/lib/libImmichTransportProbe.so").read_bytes():
                raise RuntimeError("Module bytes mismatch")
            command(sys.executable,str(ROOT/"scripts/stage-public-ca.py"),str(root/"public.pem"))
            for asset, name in (("transport-probe-ca.pem","fixture.pem"),("transport-probe-wrong-ca.pem","wrong.pem")):
                data = (root/name).read_bytes()
                if b"PRIVATE KEY" in data or data != (tls/asset).read_bytes():
                    raise RuntimeError("Invalid fixture CA asset")
            print("PASS",arch,"package, module and CA identity",flush=True)
    return main, probe/"build/aarch64-release/caresnetworkprobe_aarch64.vpkg", tls

def run(output):
    main, probe, tls = preflight()
    output.mkdir(parents=True,exist_ok=False)
    fixture_log, device_log = output/"fixture.log", output/"device.log"
    fixture = stream = keypress = None
    ports = []
    attempted = False
    try:
        with fixture_log.open("w") as out:
            fixture = subprocess.Popen([sys.executable,"-u",str(ROOT/"tests/vega_https_probe_server.py"),"serve",str(tls)],
                                       stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        until(lambda: fixture_log.read_text().startswith("READY\n"),5,"Fixture did not bind")
        for port in ("18783","18784","18785"):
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
        def events():
            return [line for line in device_log.read_text(errors="replace").splitlines()
                    if f"com.manantra.immichvegatv.netprobe[{pid}]" in line and "CARES_TRANSPORT_MATRIX" in line]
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
    run(parser.parse_args().output.resolve())
