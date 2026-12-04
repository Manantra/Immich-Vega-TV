# SPDX-License-Identifier: GPL-3.0-only
"""Compare completed scoped PSS controls; raw units, not a leak detector."""
import argparse
import json
import math
from pathlib import Path
import re
from run_managed_memory_controls import (SCOPED_LONG, SCOPED_OWNERSHIP, SCOPED_FOCUS, SCOPED_THUMBNAIL, SCOPED_RESIZE,
    ASSET_MODES, labels_for, verify_messages, verify_requests)
from vvd_memory_monitor import FIELDS

MODES=(SCOPED_LONG,SCOPED_OWNERSHIP,*ASSET_MODES,SCOPED_FOCUS,SCOPED_THUMBNAIL,SCOPED_RESIZE)

def read_run(root,mode):
    if mode not in MODES:raise ValueError("Unexpected comparison mode")
    root=Path(root)
    if json.loads((root/"profile.json").read_text())!={"mode":mode,"profile":"pss"}:
        raise ValueError("Unexpected measurement profile")
    phases=json.loads((root/"memory/phases.json").read_text())
    if [p["phase"] for p in phases]!=labels_for(mode):
        raise ValueError("Incomplete or unexpected measurement phases")
    pid=phases[0]["pid"]
    if type(pid) is not int or pid<=0 or any(p["pid"]!=pid for p in phases):
        raise ValueError("Invalid or changed process")
    for p in phases:
        if type(p["samples"]) is not int or p["samples"]<3:
            raise ValueError("Insufficient samples")
        for field in FIELDS:
            value=p[field]
            if type(value) not in (int,float) or not math.isfinite(value) or value<0:
                raise ValueError("Invalid memory value")
    if phases[0]["TOTAL_Pss"]<=0:raise ValueError("Invalid baseline")
    markers=[m.group(1) for line in (root/"device.log").read_text().splitlines()
        if f"com.manantra.immichvegatv.netprobe[{pid}]" in line and
        (m:=re.search(r"'IMMICH_MEMORY_CONTROL', '([^']*)'",line))]
    verify_messages(markers,mode)
    verify_requests(root/"fixture.log",mode)
    base,final=phases[0],phases[-1]
    return {"mode":mode,"pid":pid,"phase_samples":sum(p["samples"] for p in phases),
        "metrics":{f:{"baseline":base[f],"idle_late":final[f],"delta":final[f]-base[f]}
                   for f in FIELDS},
        "pss_growth_percent":100*(final["TOTAL_Pss"]-base["TOTAL_Pss"])/base["TOTAL_Pss"],
        "phases":[{"phase":p["phase"],"pss":p["TOTAL_Pss"],"delta_pss":p["TOTAL_Pss"]-base["TOTAL_Pss"]}
                  for p in phases]}

def compare(reports):
    if len(reports)<2 or len({r["mode"] for r in reports})!=len(reports):
        raise ValueError("Expected distinct control modes")
    if len({r["pid"] for r in reports})!=len(reports):
        raise ValueError("Expected fresh independent processes")
    by_mode={r["mode"]:r for r in reports}
    pairs=[]
    for first,second in ((SCOPED_LONG,SCOPED_OWNERSHIP),(ASSET_MODES[1],ASSET_MODES[0]),(SCOPED_LONG,SCOPED_FOCUS),(SCOPED_LONG,SCOPED_THUMBNAIL),(SCOPED_LONG,SCOPED_RESIZE)):
        if first not in by_mode or second not in by_mode:continue
        a,b=by_mode[first],by_mode[second]
        if [p["phase"] for p in a["phases"]]!=[p["phase"] for p in b["phases"]]:
            raise ValueError("Unmatched measurement phases")
        pairs.append({"first":first,"second":second,
            "workload_note":"Different thumbnail counts (84 versus 28); UX/workload tradeoff" if second==SCOPED_FOCUS else "Same image count; viewer quality 720-square preview versus 250-square thumbnail" if second==SCOPED_THUMBNAIL else "Same image bytes and counts; default versus explicit resize on gallery and viewer" if second==SCOPED_RESIZE else "Matched image workload",
            "idle_delta_difference":{f:a["metrics"][f]["delta"]-b["metrics"][f]["delta"] for f in FIELDS},
            "phase_delta_pss_difference":[{"phase":p["phase"],"difference":p["delta_pss"]-q["delta_pss"]}
                    for p,q in zip(a["phases"],b["phases"])]})
    if not pairs:raise ValueError("No matched comparison pair")
    return {"runs":reports,"matched_pairs":pairs,
            "limitations":"Single-run observations in raw monitor units; not proof of cache behavior, a leak, or a production budget."}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for mode in MODES:parser.add_argument("--"+mode,type=Path)
    args=parser.parse_args()
    reports=[]
    for mode in MODES:
        path=getattr(args,mode.replace("-","_"))
        if path is not None:reports.append(read_run(path,mode))
    print(json.dumps(compare(reports),indent=2,allow_nan=False))

if __name__=="__main__":main()
