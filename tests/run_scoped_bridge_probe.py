#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Run the isolated scoped bridge only with explicit main-reinstall approval."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from run_native_lifecycle_probe import ROOT, MAIN, PROBE, command, device, until, stop, verify_managed_packages
from run_managed_memory_controls import preflight, PORT, SERIAL, state, vda_args, app_args
from verified_main_restore import verify_restore, verify_digest
from vega_scoped_fixture import verify, verify_navigation

MESSAGES=["START scoped bridge","PASS 12 gallery leases","PASS 2 viewer leases","ALL PASS scoped bridge"]

def verify_messages(messages,path):
    if messages!=MESSAGES:raise ValueError("Unexpected scoped bridge result")
    verify(path)

NAV_MARKERS=["PASS scoped navigation full gallery","PASS scoped navigation selection and previous photo",
             "PASS scoped navigation slideshow pause and resume","PASS scoped navigation return focus",
             "PASS scoped navigation closed same process"]
def verify_navigation_result(ui_log,device_log,fixture_log):
    lines=ui_log.read_text(errors="replace").splitlines()
    pids=[int(m.group(1)) for line in lines if (m:=re.fullmatch(r"SCOPED_NAVIGATION_PID ([1-9][0-9]*)",line))]
    if len(pids)!=1 or [line for line in lines if line.startswith("PASS scoped navigation")]!=NAV_MARKERS:
        raise ValueError("Unexpected navigation UI result")
    messages=[m.group(1) for line in device_log.read_text(errors="replace").splitlines()
              if f"com.manantra.immichvegatv.netprobe[{pids[0]}]" in line and
              (m:=re.search(r"'IMMICH_SCOPED_NAV', '([^']*)'",line))]
    if messages!=["START","CLOSED"]:raise ValueError("Unexpected scoped navigation device result")
    verify_navigation(fixture_log)
    return pids[0]

def run(output,*,allow_main_reinstall=False,navigation=False,restore_package=None,restore_sha256=None):
    if not allow_main_reinstall:raise ValueError("Scoped bridge test requires explicit approval for possible main-app preference loss")
    main_pkg=verify_restore(restore_package,restore_sha256)
    preflight()
    if navigation and subprocess.run(["lsof","-nP","-iTCP:4723","-sTCP:LISTEN"],stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL).returncode!=1:
        raise RuntimeError("Appium port not confirmed free")
    project="CaresManagedScopedNavigationProbe" if navigation else "CaresManagedScopedProbe"
    pkg=ROOT/".vega-local"/project/f"build/aarch64-release/{project.lower()}_aarch64.vpkg"
    verify_managed_packages(managed_formats=True,managed_scoped=not navigation,managed_scoped_navigation=navigation)
    output.mkdir(parents=True,exist_ok=False)
    (output/"restore-sha256.txt").write_text(restore_sha256+"\n")
    fixture_log=output/"fixture.log";log=output/"device.log"
    server=stream=keypress=ui=None
    install_attempted=owns_mapping=False
    try:
        with fixture_log.open("w") as out:
            server=subprocess.Popen([sys.executable,"-u",str(ROOT/"tests/vega_scoped_fixture.py"),"serve",
              str(ROOT/".vega-local/cares-managed-formats-tls")],stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        until(lambda:fixture_log.read_text().startswith("READY\n"),5,"Fixture not ready")
        device("start-port-forwarding","--port",PORT,"--forward","false")
        owns_mapping=True
        with log.open("w") as out:
            stream=subprocess.Popen(vda_args("shell","loggingctl log -f -v com.manantra.immichvegatv.netprobe"),
                                    stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        time.sleep(1)
        install_attempted=True
        print(command(*app_args(pkg,PROBE),timeout=45),flush=True)
        pid=until(lambda:s[0] if (s:=state()) and s[1]=="VISIBLE" else None,15,"Probe not visible",.2)
        if navigation:
            ui_log=output/"ui.log"
            with ui_log.open("w") as out:
                ui=subprocess.Popen(["bash",str(ROOT/"scripts/run-vvd-ui.sh")],cwd=ROOT,
                    env={**os.environ,"IMMICH_UI_SCENARIO":"scoped-navigation","IMMICH_UI_DEVICE_SERIAL":SERIAL,"IMMICH_UI_NO_SCREENSHOTS":"1",
                         "IMMICH_SCOPED_NAV_APPROVED":"1"},stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
            if ui.wait(timeout=420)!=0:raise RuntimeError("Navigation UI test failed; see ui.log")
            nav_pid=verify_navigation_result(ui_log,log,fixture_log)
            print("PASS scoped navigation PID",nav_pid,flush=True)
            return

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
        keypress=subprocess.Popen(vda_args("shell","inputd-cli button_press KEY_ENTER"),
                                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        until(expect,60,"Scoped bridge result missing",.2)
        verify_messages(messages(),fixture_log)
        print("PASS scoped bridge PID",pid,messages(),flush=True)
    finally:
        errors=[]
        def cleanup(name,action):
            try:action()
            except Exception as e:errors.append(name+": "+str(e))
        cleanup("ui",lambda:stop(ui))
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
                verify_digest(main_pkg,restore_sha256)
                print(command(*app_args(main_pkg,MAIN),timeout=45),flush=True)
                def visible():
                    rows=command(*vda_args("shell","vlcm list")).splitlines()
                    return any(len(l.split())>=5 and l.split()[0]==MAIN and l.split()[4]=="VISIBLE" for l in rows)
                until(visible,15,"Main not visible",.2)
                if MAIN not in device("installed-apps").splitlines() or PROBE in device("installed-apps").splitlines():
                    raise RuntimeError("Unexpected installed apps after cleanup")
            cleanup("restore main",restore)
        if owns_mapping:
            cleanup("mapping absence",lambda:check_mapping())
        if navigation:
            def check_appium():
                if subprocess.run(["lsof","-nP","-iTCP:4723","-sTCP:LISTEN"],stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL).returncode!=1:
                    raise RuntimeError("Appium listener not confirmed closed")
            cleanup("Appium absence",check_appium)
        if errors:raise RuntimeError("Cleanup incomplete: "+"; ".join(errors))

def check_mapping():
    if device("is-port-forwarded","--port",PORT,"--forward","false")!="false":
        raise RuntimeError("Reverse mapping still present")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--allow-main-reinstall",action="store_true")
    parser.add_argument("--navigation",action="store_true")
    parser.add_argument("--restore-package",type=Path,required=True)
    parser.add_argument("--restore-sha256",required=True)
    args=parser.parse_args()
    if not args.allow_main_reinstall:parser.error("Explicit main-app reinstall approval required")
    run(args.output.resolve(),allow_main_reinstall=args.allow_main_reinstall,navigation=args.navigation,restore_package=args.restore_package,restore_sha256=args.restore_sha256)
