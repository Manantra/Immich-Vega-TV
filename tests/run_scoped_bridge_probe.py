#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Run the isolated scoped bridge only with explicit main-reinstall approval."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import time
from run_native_lifecycle_probe import ROOT, MAIN, PROBE, command, device, state, until, stop, verify_managed_packages
from run_managed_memory_controls import preflight, PORT
from vega_scoped_fixture import verify

MESSAGES=["START scoped bridge","PASS 12 gallery leases","PASS 2 viewer leases","ALL PASS scoped bridge"]
MAIN_HASH="d5a83a52e0c12d4fc6ff2c927abe91461b9c6900d85ff07d92eca7b89978f710"

def verify_messages(messages,path):
    if messages!=MESSAGES:raise ValueError("Unexpected scoped bridge result")
    verify(path)

def run(output,*,allow_main_reinstall=False):
    if not allow_main_reinstall:raise ValueError("Scoped bridge test requires explicit approval for possible main-app preference loss")
    preflight()
    main_pkg=ROOT/".vega-local/ImmichVegaTV-quality-8a76d6a/build/aarch64-release/immichvegatv_aarch64.vpkg"
    if hashlib.sha256(main_pkg.read_bytes()).hexdigest()!=MAIN_HASH:raise ValueError("Unexpected main restore package")
    project="CaresManagedScopedProbe"
    pkg=ROOT/".vega-local"/project/f"build/aarch64-release/{project.lower()}_aarch64.vpkg"
    verify_managed_packages(managed_formats=True,managed_scoped=True)
    output.mkdir(parents=True,exist_ok=False)
    fixture_log=output/"fixture.log";log=output/"device.log"
    server=stream=keypress=None
    install_attempted=owns_mapping=False
    try:
        with fixture_log.open("w") as out:
            server=subprocess.Popen([sys.executable,"-u",str(ROOT/"tests/vega_scoped_fixture.py"),"serve",
              str(ROOT/".vega-local/cares-managed-formats-tls")],stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        until(lambda:fixture_log.read_text().startswith("READY\n"),5,"Fixture not ready")
        device("start-port-forwarding","--port",PORT,"--forward","false")
        owns_mapping=True
        with log.open("w") as out:
            stream=subprocess.Popen(["vega","exec","vda","shell","loggingctl log -f -v com.manantra.immichvegatv.netprobe"],
                                    stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        time.sleep(1)
        install_attempted=True
        print(command("vega","run-app",str(pkg),PROBE,timeout=45),flush=True)
        pid=until(lambda:s[0] if (s:=state()) and s[1]=="VISIBLE" else None,15,"Probe not visible",.2)
        def messages():
            return [m.group(1) for line in log.read_text(errors="replace").splitlines()
                    if f"com.manantra.immichvegatv.netprobe[{pid}]" in line and (m:=re.search(r"'IMMICH_SCOPED_PROBE', '([^']*)'",line))]
        def expect():
            if state()!=(pid,"VISIBLE"):raise RuntimeError("Lost probe process")
            current=messages()
            if any(m.startswith("FAIL") for m in current):raise RuntimeError("Scoped bridge reported failure")
            return len(current)>=len(MESSAGES)
        time.sleep(5)
        if state()!=(pid,"VISIBLE"):raise RuntimeError("Lost foreground before input")
        keypress=subprocess.Popen(["vega","exec","vda","shell","inputd-cli button_press KEY_ENTER"],
                                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        until(expect,60,"Scoped bridge result missing",.2)
        verify_messages(messages(),fixture_log)
        print("PASS scoped bridge PID",pid,messages(),flush=True)
    finally:
        errors=[]
        def cleanup(name,action):
            try:action()
            except Exception as e:errors.append(name+": "+str(e))
        cleanup("input",lambda:stop(keypress))
        cleanup("log",lambda:stop(stream))
        if install_attempted:
            def terminate():
                if PROBE in device("running-apps").splitlines():device("terminate-app","--appName",PROBE)
            def uninstall():
                if PROBE in device("installed-apps").splitlines():device("uninstall-app","--appName",PROBE)
            cleanup("terminate",terminate);cleanup("uninstall",uninstall)
        cleanup("fixture",lambda:stop(server))
        if owns_mapping:cleanup("mapping",lambda:device("stop-port-forwarding","--port",PORT,"--forward","false"))
        if install_attempted:
            def restore():
                print(command("vega","run-app",str(main_pkg),MAIN,timeout=45),flush=True)
                def visible():
                    rows=command("vega","exec","vda","shell","vlcm list").splitlines()
                    return any(len(l.split())>=5 and l.split()[0]==MAIN and l.split()[4]=="VISIBLE" for l in rows)
                until(visible,15,"Main not visible",.2)
                if MAIN not in device("installed-apps").splitlines() or PROBE in device("installed-apps").splitlines():
                    raise RuntimeError("Unexpected installed apps after cleanup")
            cleanup("restore main",restore)
        if owns_mapping:
            cleanup("mapping absence",lambda:check_mapping())
        if errors:raise RuntimeError("Cleanup incomplete: "+"; ".join(errors))

def check_mapping():
    if device("is-port-forwarded","--port",PORT,"--forward","false")!="false":
        raise RuntimeError("Reverse mapping still present")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--allow-main-reinstall",action="store_true")
    args=parser.parse_args()
    if not args.allow_main_reinstall:parser.error("Explicit main-app reinstall approval required")
    run(args.output.resolve(),allow_main_reinstall=args.allow_main_reinstall)
