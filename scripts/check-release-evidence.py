#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Offline release evidence completeness check; never authorizes or uploads."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import datetime

# R18 is the actual submission, not a pre-submission condition.
GATES=tuple(f"R{i:02}" for i in range(1,18))+("R19",)
ARCHES={"armv7","aarch64","x86_64"}
HEX=re.compile(r"[0-9a-f]{64}")
COMMIT=re.compile(r"[0-9a-f]{40}")

def require(ok,message):
    if not ok:raise ValueError(message)

def digest_file(root,ref,artifact=False):
    require(isinstance(ref,dict) and set(ref)=={"path","sha256"},"Invalid evidence reference")
    path=ref["path"];expected=ref["sha256"]
    require(isinstance(path,str) and path and isinstance(expected,str) and HEX.fullmatch(expected),"Invalid evidence path or digest")
    rel=Path(path)
    require(not rel.is_absolute() and ".." not in rel.parts,"Evidence must remain inside local evidence directory")
    current=root
    for part in rel.parts:
        current=current/part
        require(not current.is_symlink(),"Symlink evidence refused")
    require(current.is_file(),"Evidence file missing")
    size=current.stat().st_size
    require(0<size<=1024*1024*1024,"Invalid evidence file size")
    if artifact:require(current.suffix==".vpkg","Require VPKG artifact")
    with current.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
    require(actual==expected,"Evidence digest mismatch")
    return actual

def evaluate(record,root):
    require(isinstance(record,dict) and set(record)=={"schema","source_commit","target_architectures","artifacts","gates"},"Invalid release record fields")
    require(record["schema"]==1,"Unknown release record schema")
    commit=record["source_commit"]
    require(commit is None or isinstance(commit,str) and COMMIT.fullmatch(commit),"Invalid source commit")
    targets=record["target_architectures"]
    require(isinstance(targets,list) and all(isinstance(a,str) and a in ARCHES for a in targets) and len(targets)==len(set(targets)),"Invalid target architectures")
    artifacts=record["artifacts"]
    require(isinstance(artifacts,dict) and set(artifacts)<=set(targets),"Unexpected artifact architecture")
    actual={}
    for arch,ref in artifacts.items():actual[arch]=digest_file(root,ref,artifact=True)
    require(len(set(actual.values()))==len(actual),"Identical artifact digest across architectures")
    scope=None
    if commit and targets and set(actual)==set(targets):
        scope=hashlib.sha256(json.dumps({"source_commit":commit,"artifacts":actual},sort_keys=True,separators=(",",":")).encode()).hexdigest()
    gates=record["gates"]
    require(isinstance(gates,dict) and set(gates)==set(GATES),"Require all pre-submission gate records")
    pending=[]
    for gate in GATES:
        entry=gates[gate]
        require(isinstance(entry,dict),"Invalid gate record")
        if entry.get("status")=="open":
            require(set(entry)=={"status"},"Unexpected open gate fields")
            pending.append(gate)
            continue
        require(set(entry)=={"status","scope","reviewed_by","reviewed_at","evidence"} and entry["status"]=="accepted","Invalid gate status")
        require(scope is not None and entry["scope"]==scope,"Gate evidence is not bound to exact candidate")
        reviewer=entry["reviewed_by"]
        require(isinstance(reviewer,str) and 2<=len(reviewer.strip())<=120 and reviewer.strip().lower() not in {"todo","tbd","unknown","placeholder"},"Missing reviewer")
        require(isinstance(entry["reviewed_at"],str),"Missing review timestamp")
        stamp=datetime.datetime.fromisoformat(entry["reviewed_at"])
        require(stamp.tzinfo is not None and stamp<=datetime.datetime.now(datetime.timezone.utc),"Invalid review timestamp")
        refs=entry["evidence"]
        require(isinstance(refs,list) and 1<=len(refs)<=20,"Missing gate evidence")
        for ref in refs:digest_file(root,ref)
    return {"scope":scope,"open_gates":pending,"missing_architectures":sorted(set(targets)-set(actual)),
            "ready_for_manual_review":scope is not None and not pending}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record",type=Path)
    args=parser.parse_args()
    try:
        require(args.record.is_file() and not args.record.is_symlink() and args.record.stat().st_size<=262144,"Invalid release record")
        with args.record.open() as f:record=json.load(f)
        result=evaluate(record,args.record.resolve().parent)
    except (ValueError,OSError,TypeError) as error:
        print("INVALID release evidence: "+str(error),file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2))
    print("Completeness only; evidence truth, signatures, rights, testing and submission approval require independent review.")
    return 0 if result["ready_for_manual_review"] else 1

if __name__=="__main__":sys.exit(main())
