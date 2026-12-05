#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Terminate only the disposable VVD diagnostic with two synthetic files held."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import time
from run_native_lifecycle_probe import ROOT, MAIN, PROBE, command, device, state, until, stop, verify_managed_packages, vda_args, app_args
from run_managed_memory_controls import preflight, PORT
from verified_main_restore import verify_restore, restore_main, add_restore_arguments, check_mapping_absent
from vega_managed_render_fixture import event
from vega_response_cancel_fixture import read_events

def verify_messages(first,second):
    if first!=["RECOVERED 0","HELD 2"]:
        raise ValueError("Unexpected first process sequence")
    if len(second)!=3 or second[1:]!=["HELD 2","CLEAN PASS"] or second[0] not in ("RECOVERED 0","RECOVERED 1","RECOVERED 2"):
        raise ValueError("Unexpected restart sequence")
    return int(second[0][-1])

def verify_requests(path):
    if read_events(path)!=[event(0),event(1),event(0),event(1)]:
        raise ValueError("Unexpected recovery fixture sequence")

FIXTURE_PASS="PASS recovered 2; partial removed; live owner and unknown refused; foreign unchanged; clean reopen"

def verify_fixture_only(messages,path):
    if messages!=["FIXTURE START",FIXTURE_PASS] or read_events(path)!=[]:
        raise ValueError("Unexpected offline recovery fixture result")

def run(output,fixture_only=False,*,allow_main_reinstall=False,restore_package=None,restore_sha256=None):
    if not allow_main_reinstall:
        raise ValueError("Diagnostic test requires approval for possible main-app reinstall")
    main_pkg=verify_restore(restore_package,restore_sha256)
    preflight()
    verify_managed_packages(managed_formats=True,managed_recovery=not fixture_only,managed_recovery_fixture=fixture_only)
    output.mkdir(parents=True,exist_ok=False)
    (output/"restore-sha256.txt").write_text(restore_sha256+"\n")
    fixture_log=output/"fixture.log"
    log=output/"device.log"
    project="CaresManagedRecoveryFixtureProbe" if fixture_only else "CaresManagedRecoveryProbe"
    pkg=ROOT/".vega-local"/project/f"build/aarch64-release/{project.lower()}_aarch64.vpkg"
    if not main_pkg.is_file() or not pkg.is_file():raise RuntimeError("Missing package")
    server=stream=keypress=None
    install_attempted=owns_mapping=False
    try:
        with fixture_log.open("w") as out:
            server=subprocess.Popen([sys.executable,"-u",str(ROOT/"tests/vega_managed_render_fixture.py"),"serve",
              str(ROOT/".vega-local/cares-managed-formats-tls")],stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        until(lambda:fixture_log.read_text().startswith("READY\n"),5,"Fixture not ready")
        if not fixture_only:
            device("start-port-forwarding","--port",PORT,"--forward","false")
            owns_mapping=True
        with log.open("w") as out:
            stream=subprocess.Popen(vda_args("shell","loggingctl log -f -v com.manantra.immichvegatv.netprobe"),
                                    stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        time.sleep(1)
        install_attempted=True
        print(command(*app_args(pkg,PROBE),timeout=45),flush=True)
        first=until(lambda:s[0] if (s:=state()) and s[1]=="VISIBLE" else None,15,"Probe not visible",.2)
        def messages(pid):
            return [m.group(1) for line in log.read_text(errors="replace").splitlines()
                    if f"com.manantra.immichvegatv.netprobe[{pid}]" in line and (m:=re.search(r"'IMMICH_RECOVERY_PROBE', '([^']*)'",line))]
        def expect(pid,count):
            current=messages(pid)
            if any(m.startswith("FAIL") for m in current):raise RuntimeError("Recovery probe reported failure")
            return len(current)>=count
        def enter(pid):
            if state()!=(pid,"VISIBLE"):raise RuntimeError("Lost foreground")
            return subprocess.Popen(vda_args("shell","inputd-cli button_press KEY_ENTER"),
                                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        time.sleep(5)
        keypress=enter(first)
        if fixture_only:
            until(lambda:expect(first,2),15,"Offline fixture result missing",.2)
            stop(keypress);keypress=None
            if state()!=(first,"VISIBLE"):raise RuntimeError("Lost fixture process")
            verify_fixture_only(messages(first),fixture_log)
            print("PASS offline recovery PID",first,messages(first),flush=True)
            return
        until(lambda:expect(first,2),25,"First file leases missing",.2)
        if messages(first)!=["RECOVERED 0","HELD 2"] or read_events(fixture_log)!=[event(0),event(1)]:
            raise RuntimeError("Unexpected first leases")
        stop(keypress);keypress=None
        print("PASS first PID",first,"holds two bounded synthetic files",flush=True)
        print(device("terminate-app","--appName",PROBE),flush=True)
        until(lambda:state() is None and PROBE not in device("running-apps").splitlines(),10,"Probe still running",.2)
        device("launch-app","--appName",PROBE)
        second=until(lambda:s[0] if (s:=state()) and s[1]=="VISIBLE" and s[0]!=first else None,15,"No fresh process",.2)
        time.sleep(5)
        keypress=enter(second)
        until(lambda:expect(second,2),25,"Restart file leases missing",.2)
        stop(keypress);keypress=None
        print("Restart PID",second,messages(second),flush=True)
        keypress=enter(second)
        until(lambda:expect(second,3),15,"Clean close missing",.2)
        if state()!=(second,"VISIBLE"):raise RuntimeError("Lost final process")
        count=verify_messages(messages(first),messages(second))
        verify_requests(fixture_log)
        print("PASS fresh process and clean close; recovered stale files:",count,flush=True)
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
        if install_attempted:cleanup("restore main",lambda:restore_main(main_pkg,restore_sha256))
        if owns_mapping:cleanup("mapping absence",lambda:check_mapping_absent(PORT))
        if errors:raise RuntimeError("Cleanup incomplete: "+"; ".join(errors))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--fixture-only",action="store_true")
    add_restore_arguments(parser)
    args=parser.parse_args()
    run(args.output.resolve(),args.fixture_only,allow_main_reinstall=args.allow_main_reinstall,restore_package=args.restore_package,restore_sha256=args.restore_sha256)
