#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Separate process memory controls for the same synthetic PNG."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from run_native_lifecycle_probe import ROOT, MAIN, PROBE, LAUNCHER, SERIAL, command, device, until, stop, verify_managed_packages
from vvd_memory_monitor import MemoryMonitor
from verified_main_restore import verify_restore, verify_digest
from vega_managed_image_fixture import FIRST, route, fixture_event, png
from vega_response_cancel_fixture import read_events

LABELS=["baseline","held-1","cleared-1","held-2","cleared-2","idle"]
LONG_LABELS=["baseline",*[label for i in range(1,7) for label in (f"held-{i}",f"cleared-{i}")],"idle-early","idle-late"]
RENDER_LABELS=["baseline","display-1","display-2","display-3","resumed","display-4","display-5","display-6","cleared","idle-late"]
LONG_FILE_LABELS=["baseline","display-1","display-2","display-3","resumed",*[f"display-{i}" for i in range(4,13)],"cleared","idle-late"]
SCOPED_RENDER="scoped-gallery-render"
SCOPED_LONG="scoped-gallery-long"
SCOPED_OWNERSHIP="scoped-gallery-ownership-long"
SCOPED_FOCUS="scoped-gallery-focus-long"
SCOPED_THUMBNAIL="scoped-gallery-thumbnail-long"
SCOPED_RESIZE="scoped-gallery-resize-long"
SCOPED_MODES=(SCOPED_RENDER,SCOPED_LONG,SCOPED_OWNERSHIP,SCOPED_FOCUS,SCOPED_THUMBNAIL,SCOPED_RESIZE)
ASSET_PROJECTS={"scoped-assets-repeated":"ScopedRepeatedAssetsProbe",
                "scoped-assets-distinct":"ScopedDistinctAssetsProbe"}
ASSET_MODES=tuple(ASSET_PROJECTS)
SCOPED_LABELS=["baseline","gallery-1","viewer-1","viewer-2","gallery-2","cleared","idle-late"]
SCOPED_LONG_LABELS=["baseline","gallery-1",*[label for i in range(1,7) for label in (f"viewer-{2*i-1}",f"viewer-{2*i}",f"gallery-{i+1}")],"cleared","idle-late"]
def labels_for(mode):
    if mode in (SCOPED_LONG,SCOPED_OWNERSHIP,SCOPED_FOCUS,SCOPED_THUMBNAIL,SCOPED_RESIZE,*ASSET_MODES):return SCOPED_LONG_LABELS
    if mode==SCOPED_RENDER:return SCOPED_LABELS
    if mode in ("file-render-long","file-render-720"):return LONG_FILE_LABELS
    if mode in RENDER_MODES:return RENDER_LABELS
    return LONG_LABELS if mode in ("encoded-long","split-long") else LABELS

def check_memory_guard(baseline, measured):
    # Diagnostic stop threshold only, not a platform memory budget.
    if measured-baseline>150000 or measured>3*baseline:
        raise RuntimeError("Long control exceeded conservative PSS guard")

BRIDGE_MODES=("bridge-raw","js-raw","bridge-parse","bridge-uri")
PROJECT="CaresManagedMemoryProbe"
SPLIT_PROJECT="CaresManagedSplitMemoryProbe"
SPLIT_MODES=("split","split-long","split-render")
RENDER_MODES=("split-render","asset-render","file-render","file-render-long","file-render-720","file-adapter-render","file-viewer-render")
NETWORK_MODES=(*SCOPED_MODES,"transport","encoded","encoded-long",*SPLIT_MODES,"file-render","file-render-long","file-render-720","file-adapter-render","file-viewer-render")
PORT="18786"

def profile_for(mode,profile,legacy_heap):
    if mode in (*SCOPED_MODES,*ASSET_MODES,"file-adapter-render","file-viewer-render"):
        if profile!="pss" or legacy_heap:raise ValueError("Adapter rendering requires explicit pss")
        return False
    if mode in (*BRIDGE_MODES,*SPLIT_MODES,"asset-render","file-render","file-render-long","file-render-720"):
        if profile not in ("pss","heap") or legacy_heap:
            raise ValueError("Bridge, split and asset-render controls require an explicit pss or heap profile")
        return profile=="heap"
    if mode=="encoded" and profile in ("pss","heap") and not legacy_heap:
        return profile=="heap"
    if profile is not None or (legacy_heap and mode!="encoded-long"):
        raise ValueError("Unexpected memory profile")
    return legacy_heap

def existing_monitor_pids(processes,component):
    result=[]
    for line in processes.splitlines():
        # Inspect actual Perf CLI executables, not a parent shell containing
        # a command string. Restrict the check to the diagnostic component.
        m=re.match(r"^\s*(\d+)\s+(?:\S*/)?perf memory-monitor(?:\s|$)(.*)$",line)
        if m and re.search(r"(?:^|\s)--app-name\s+"+re.escape(component)+r"(?:\s|$)",m[2]):
            result.append(int(m[1]))
    return result

def verify_messages(messages,mode):
    if messages!=["START "+mode,*labels_for(mode),"ALL PASS"]:
        raise ValueError("Unexpected control phase sequence")

def verify_requests(path,mode):
    if mode==SCOPED_THUMBNAIL:
        from vega_scoped_fixture import verify_thumbnail_viewer
        return verify_thumbnail_viewer(path)
    if mode==SCOPED_FOCUS:
        from vega_scoped_fixture import verify_focus
        return verify_focus(path)
    if mode in SCOPED_MODES:
        from vega_scoped_fixture import verify_render
        return verify_render(path,rounds=6 if mode in (SCOPED_LONG,SCOPED_OWNERSHIP,SCOPED_RESIZE) else 1)
    if mode=="file-adapter-render":
        from vega_managed_render_fixture import event
        recovery={"event":"recovery","synthetic_key":True,"cookie_present":False}
        if read_events(path)!=[recovery,event(0),event(1),recovery,event(2),recovery,event(0),event(1),event(2)]:
            raise ValueError("Unexpected adapter rendering requests")
        return
    if mode in ("split-render","file-render","file-render-long","file-render-720","file-viewer-render"):
        from vega_managed_render_fixture import verify
        return verify(path,cycles=12 if mode in ("file-render-long","file-render-720") else 6,size=720 if mode=="file-render-720" else 1024)
    events=read_events(path)
    expected=[{"event":"recovery","synthetic_key":True,"cookie_present":False},
              *[fixture_event(route(FIRST,"preview")) for _ in range(6 if mode in ("encoded-long","split-long") else 2)]] if mode in NETWORK_MODES else []
    if events!=expected:
        raise ValueError("Unexpected control fixture requests")

def verify_assets(project=PROJECT):
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)/"control.png"
        for arch in ("aarch64","armv7","x86_64"):
            pkg=ROOT/".vega-local"/project/f"build/{arch}-release/{project.lower()}_{arch}.vpkg"
            target.unlink(missing_ok=True)
            command("vega","exec","vpt","dump",str(pkg),"bundle/assets/ControlImage.png","--dest-path",str(target))
            if target.read_bytes()!=png(1024,1024):
                raise ValueError("Packaged PNG differs from network fixture")
    print("PASS all packaged PNGs byte-identical to network fixture",flush=True)

def verify_render_assets():
    from vega_managed_render_fixture import picture
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)/"render.png"
        for arch in ("aarch64","armv7","x86_64"):
            pkg=ROOT/".vega-local"/SPLIT_PROJECT/f"build/{arch}-release/{SPLIT_PROJECT.lower()}_{arch}.vpkg"
            for index,name in enumerate(("RenderA.png","RenderB.png","RenderC.png")):
                target.unlink(missing_ok=True)
                command("vega","exec","vpt","dump",str(pkg),"bundle/assets/"+name,"--dest-path",str(target))
                if target.read_bytes()!=picture(index):raise ValueError("Packaged render PNG mismatch")
    print("PASS all three render assets byte-identical across architectures",flush=True)

def vda_args(*args):
    return ["vega","exec","vda","-s",SERIAL,*args]

def app_args(package,component):
    return ["vega","run-app",str(package),component,"--deviceId",SERIAL]

def state():
    rows=[line.split() for line in command(*vda_args("shell","vlcm list")).splitlines()
          if line.split() and line.split()[0]==PROBE]
    if len(rows)==1 and len(rows[0])>=5:return int(rows[0][2]),rows[0][4]
    return None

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

def preflight():
    existing=existing_monitor_pids(command("ps","-axo","pid=,command="),PROBE)
    if existing:raise RuntimeError("Existing scoped memory monitor: "+str(existing))
    devices=[line.split() for line in command("vega","exec","vda","devices").splitlines()
             if line.strip() and not line.startswith("List of devices")]
    validate_devices(devices,command("adb","devices","-l") if devices==[[SERIAL,"device"],["emulator-5556","device"]] or devices==[["emulator-5556","device"],[SERIAL,"device"]] else None)
    if command(*vda_args("get-serialno"))!=SERIAL:raise RuntimeError("VDA serial mismatch")
    import json
    info=json.loads(device("info"))
    if info.get("simulated") is not True or info.get("profile")!="tv" or info.get("os")!="vega" or info.get("architecture")!="aarch64" or info.get("deviceName")!=SERIAL:raise RuntimeError("Only simulated TV allowed")
    installed=device("installed-apps").splitlines()
    if PROBE in installed or MAIN not in installed or LAUNCHER not in installed:raise RuntimeError("Unexpected app set")
    if device("is-port-forwarded","--port",PORT,"--forward","false")!="false":raise RuntimeError("Existing mapping")

def run(output,mode,heap=False,*,allow_main_reinstall=False,restore_package=None,restore_sha256=None):
    if not allow_main_reinstall:
        raise ValueError("Diagnostic test requires approval for possible main-app reinstall")
    if mode in (SCOPED_LONG,SCOPED_OWNERSHIP,SCOPED_FOCUS,SCOPED_THUMBNAIL,SCOPED_RESIZE,*ASSET_MODES) and heap:raise ValueError("Long gallery requires PSS")
    main_pkg=verify_restore(restore_package,restore_sha256)
    labels=labels_for(mode)
    preflight()
    output.mkdir(parents=True,exist_ok=False)
    import json
    (output/"profile.json").write_text(json.dumps({"mode":mode,"profile":"heap" if heap else "pss"})+"\n")
    (output/"restore-sha256.txt").write_text(restore_sha256+"\n")
    fixture_log=output/"fixture.log"
    log=output/"device.log"
    project=ASSET_PROJECTS[mode] if mode in ASSET_MODES else "CaresManagedScopedResizeProbe" if mode==SCOPED_RESIZE else "CaresManagedScopedThumbnailProbe" if mode==SCOPED_THUMBNAIL else "CaresManagedScopedFocusProbe" if mode==SCOPED_FOCUS else "CaresManagedScopedOwnershipProbe" if mode==SCOPED_OWNERSHIP else "CaresManagedScopedLongGalleryProbe" if mode==SCOPED_LONG else "CaresManagedScopedGalleryProbe" if mode==SCOPED_RENDER else "CaresManagedFileViewerProbe" if mode=="file-viewer-render" else "CaresManagedFileAdapterProbe" if mode=="file-adapter-render" else "CaresManagedSmallFileProbe" if mode=="file-render-720" else "CaresManagedLongFileProbe" if mode=="file-render-long" else "CaresManagedFileProbe" if mode=="file-render" else "CaresManagedBridgeProbe" if mode in BRIDGE_MODES else SPLIT_PROJECT if mode in (*SPLIT_MODES,"asset-render") else PROJECT
    pkg=ROOT/".vega-local"/project/f"build/aarch64-release/{project.lower()}_aarch64.vpkg"
    if not main_pkg.is_file() or not pkg.is_file():raise RuntimeError("Missing package")
    server=stream=keypress=None
    install_attempted=owns_mapping=False
    try:
        # Keep the independent fixture running in both modes. Asset mode
        # must issue no requests and deliberately has no reverse mapping.
        with fixture_log.open("w") as out:
            server=subprocess.Popen([sys.executable,"-u",str(ROOT/"tests"/("vega_scoped_fixture.py" if mode in SCOPED_MODES else "vega_managed_render_fixture.py" if mode in RENDER_MODES else "vega_managed_image_fixture.py")),"serve",
                str(ROOT/".vega-local/cares-managed-formats-tls"),*(["--size","720"] if mode=="file-render-720" else [])],stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        until(lambda: fixture_log.read_text().startswith("READY\n"),5,"Fixture not ready")
        if mode in NETWORK_MODES:
            device("start-port-forwarding","--port",PORT,"--forward","false")
            owns_mapping=True
        with log.open("w") as out:
            stream=subprocess.Popen(vda_args("shell","loggingctl log -f -v com.manantra.immichvegatv.netprobe"),stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        time.sleep(1)
        install_attempted=True
        print(command(*app_args(pkg,PROBE),timeout=45),flush=True)
        pid=until(lambda: (s[0] if (s:=state()) and s[1]=="VISIBLE" else None),15,"Probe not visible",.2)
        print("Control",mode,"PID",pid,flush=True)
        def messages():
            return [m.group(1) for line in log.read_text(errors="replace").splitlines()
                    if f"com.manantra.immichvegatv.netprobe[{pid}]" in line and (m:=re.search(r"'IMMICH_MEMORY_CONTROL', '([^']*)'",line))]
        def lifecycle():
            return [m.group(1) for line in log.read_text(errors="replace").splitlines()
                    if f"com.manantra.immichvegatv.netprobe[{pid}]" in line and (m:=re.search(r"'IMMICH_RENDER_LIFECYCLE', '([^']*)'",line))]
        with MemoryMonitor(output/"memory",heap=heap,component=PROBE) as monitor:
            def ready():
                with monitor.lock:return sum(r["pid"]==(None if heap else pid) for r in monitor.rows)>=3
            until(ready,35,"No monitor samples",.2)
            time.sleep(3)
            if state()!=(pid,"VISIBLE"):raise RuntimeError("Lost foreground")
            keypress=subprocess.Popen(vda_args("shell","inputd-cli button_press KEY_ENTER"),
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
            def next_label(i):
                current=messages()
                if any(m.startswith("FAIL") for m in current):raise RuntimeError("Control reported failure")
                if current and current[0]!="START "+mode:raise RuntimeError("Wrong control selected")
                return len(current)>i+1
            for i,label in enumerate(labels):
                until(lambda:next_label(i),25,"Missing control phase "+label,.1)
                expected=["START "+mode,*labels[:i+1]]
                if messages()!=expected or state()!=(pid,"VISIBLE"):raise RuntimeError("Phase/PID mismatch")
                monitor.phase(label,5)
                if messages()!=expected or monitor.phases[-1]["pid"]!=(None if heap else pid) or state()!=(pid,"VISIBLE"):
                    raise RuntimeError("Crossed phase or changed PID")
                if (mode in (*SCOPED_MODES,*ASSET_MODES,"encoded","encoded-long",*SPLIT_MODES,"asset-render","file-render","file-render-long","file-render-720","file-adapter-render","file-viewer-render") or mode in BRIDGE_MODES) and not heap:
                    check_memory_guard(monitor.phases[0]["TOTAL_Pss"],monitor.phases[-1]["TOTAL_Pss"])
                if mode in RENDER_MODES and label=="display-3":
                    print(device("launch-app","--appName",LAUNCHER),flush=True)
                    until(lambda:state()==(pid,"NOT_VISIBLE"),10,"No same-PID background",.2)
                    until(lambda:bool(lifecycle()),5,"No background close",.1)
                    prefix="CLEARED" if mode=="asset-render" else "CLOSED"
                    if len(lifecycle())!=1 or not re.fullmatch(prefix+r" background [0-9]{1,3}ms",lifecycle()[0]) or state()!=(pid,"NOT_VISIBLE"):
                        raise RuntimeError("Unexpected render background closure")
                    command(*vda_args("shell","vmsgr send orpheus://"+PROBE))
                    until(lambda:state()==(pid,"VISIBLE"),10,"No same-PID return",.2)
                    until(lambda:len(lifecycle())>=2,10,"No fresh session recovery",.1)
                    if lifecycle()[1:]!=["RECOVERED"]:raise RuntimeError("Unexpected render recovery")
                    print("PASS same-PID rendered background and warm return",flush=True)
            until(lambda:len(messages())>=len(labels)+2,20,"No control result",.2)
            verify_messages(messages(),mode)
            if mode in RENDER_MODES and (len(lifecycle())!=2 or lifecycle()[1]!="RECOVERED"):
                raise RuntimeError("Unexpected final render lifecycle")
        verify_requests(fixture_log,mode)
        print("PASS",mode,"externally verified PID and exact independent fixture events" if heap else "same-PID samples and exact independent fixture events",flush=True)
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
            cleanup("terminate",terminate)
            cleanup("uninstall",uninstall)
        cleanup("fixture",lambda:stop(server))
        if owns_mapping:cleanup("mapping",lambda:device("stop-port-forwarding","--port",PORT,"--forward","false"))
        if install_attempted:
            def restore():
                verify_digest(main_pkg,restore_sha256)
                print(command(*app_args(main_pkg,MAIN),timeout=45),flush=True)
                def visible():
                    return any(len(row.split())>=5 and row.split()[0]==MAIN and row.split()[4]=="VISIBLE"
                               for row in command(*vda_args("shell","vlcm list")).splitlines())
                until(visible,15,"Main not visible",.2)
                if MAIN not in device("installed-apps").splitlines() or PROBE in device("installed-apps").splitlines():
                    raise RuntimeError("Unexpected installed apps after cleanup")
            cleanup("restore main",restore)
        if errors:raise RuntimeError("Cleanup incomplete: "+"; ".join(errors))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("mode",choices=(*NETWORK_MODES,*ASSET_MODES,"asset","asset-render",*BRIDGE_MODES))
    parser.add_argument("profile",nargs="?",choices=("pss","heap"))
    parser.add_argument("--heap",action="store_true")
    parser.add_argument("--allow-main-reinstall",action="store_true",help="Explicit approval for possible local main-app preference loss")
    parser.add_argument("--restore-package",type=Path,required=True,help="Explicit approved main ARM64 package")
    parser.add_argument("--restore-sha256",required=True,help="Expected SHA-256 of that package")
    args=parser.parse_args()
    if not args.allow_main_reinstall:parser.error("Diagnostic test requires approval for possible main-app reinstall")
    try:verify_digest(args.restore_package,args.restore_sha256)
    except ValueError as e:parser.error(str(e))
    try:heap=profile_for(args.mode,args.profile,args.heap)
    except ValueError as e:parser.error(str(e))
    if args.mode in ASSET_MODES:
        from scoped_render_assets import verify_package
        project=ASSET_PROJECTS[args.mode]
        for arch in ("aarch64","armv7","x86_64"):
            verify_package(ROOT/".vega-local"/project/f"build/{arch}-release/{project.lower()}_{arch}.vpkg",arch)
    elif args.mode in BRIDGE_MODES:
        verify_managed_packages(managed_formats=True,managed_bridge=True)
    elif args.mode==SCOPED_RESIZE:
        verify_managed_packages(managed_formats=True,managed_scoped_resize=True)
    elif args.mode==SCOPED_THUMBNAIL:
        verify_managed_packages(managed_formats=True,managed_scoped_thumbnail=True)
    elif args.mode==SCOPED_FOCUS:
        verify_managed_packages(managed_formats=True,managed_scoped_focus=True)
    elif args.mode==SCOPED_OWNERSHIP:
        verify_managed_packages(managed_formats=True,managed_scoped_ownership=True)
    elif args.mode==SCOPED_LONG:
        verify_managed_packages(managed_formats=True,managed_scoped_long_gallery=True)
    elif args.mode==SCOPED_RENDER:
        verify_managed_packages(managed_formats=True,managed_scoped_gallery=True)
    elif args.mode=="file-viewer-render":
        verify_managed_packages(managed_formats=True,managed_file_viewer=True)
    elif args.mode=="file-adapter-render":
        verify_managed_packages(managed_formats=True,managed_file_adapter=True)
    elif args.mode=="file-render-720":
        verify_managed_packages(managed_formats=True,managed_small_file=True)
    elif args.mode=="file-render-long":
        verify_managed_packages(managed_formats=True,managed_long_file=True)
    elif args.mode=="file-render":
        verify_managed_packages(managed_formats=True,managed_file=True)
    elif args.mode=="asset-render":
        verify_managed_packages(managed_formats=True,managed_split_memory=True)
        verify_render_assets()
    elif args.mode in SPLIT_MODES:
        verify_managed_packages(managed_formats=True,managed_split_memory=True)
        verify_assets(SPLIT_PROJECT)
    else:
        verify_managed_packages(managed_formats=True,managed_memory=True)
        verify_assets()
    run(args.output.resolve()/args.mode,args.mode,heap,allow_main_reinstall=args.allow_main_reinstall,restore_package=args.restore_package,restore_sha256=args.restore_sha256)
