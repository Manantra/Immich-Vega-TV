#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Validate the exact offline-gated scoped candidate layout, not release readiness."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib

IDENTITIES={"aarch64":"com.manantra.immichscopedcandidate",
            "armv7":"com.manantra.immichscopedretailcandidate"}
MINIMAL_ID="com.manantra.immichscopedminimalnet"
ELF={"aarch64":(2,183),"armv7":(1,40)}
CA="427c064216761a1e72a8b30f0d954d08cb6e4435a82091fb865afd20c8497285"
DEMO="9d3a106125e5c093c89b9e91ec04eb1e3a340e77c83caf78894e09bae777004d"
RUNTIME="/com.amazon.kepler.runtime.react_native_kepler_4@IReactNativeKepler_0"
NEEDS={"/com.amazon.vega.os@IVega_2_0",
       "/com.amazon.kepler.async_storage__async_storage_2@IAsyncStorage__AsyncStorage_1",
       "/com.amazon.kepler.keplerscript_4@IKeplerScript_0",RUNTIME,
       "/com.amazon.kepler.w3cmedia_2@IW3cmedia_3"}
WANTS={"module":{"/com.amazon.kepler.net.net_manager@INetManager"},
       "service":{"com.amazon.mediametrics.service","com.amazon.media.server","com.amazon.gipc.uuid.*",
                  "com.amazon.media.playersession.service","com.amazon.mediabuffer.service",
                  "com.amazon.mediatransform.service","com.amazon.audio.stream","com.amazon.audio.control"},
       "privilege":{"com.amazon.devconf.privilege.accessibility"}}
FILES={"assets/kepler-sdk-version","meta-info/signature/digest","assets/asset-index.bin",
       "bundle/index.bundle","bundle/index.hermes.bundle","assets/raw/keplerscript-app-config.json",
       "bundle/assets/app.json","meta-info/build-info.json","meta-info/signature/digest.json",
       "assets/immich-demo.mp4","assets/immich-public-ca.pem","meta-info/signature/digest.json.sig",
       "meta-info/signature/digest.sig","manifest.toml"}

def require(ok,message):
    if not ok:raise ValueError(message)

def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def validate_list(text,arch):
    lines=text.splitlines()
    expected=FILES|{f"lib/{arch}/libImmichScopedTransport.so"}
    require(len(lines)==len(expected) and set(lines)==expected,"Unexpected candidate package content")

def validate_permissions(actual,expected):
    require(set(actual)==set(expected),"Unexpected permission category")
    for kind,ids in expected.items():
        rows=actual[kind]
        require(isinstance(rows,list) and all(isinstance(row,dict) and set(row)=={"id"} for row in rows),"Unexpected permission structure")
        require(len(rows)==len(ids) and {row["id"] for row in rows}==ids,"Changed permission set")

def validate_manifest(m,arch,minimal_network=False):
    require(not minimal_network or arch=="aarch64","Minimal network candidate is ARM64 only")
    identity=MINIMAL_ID if minimal_network else IDENTITIES[arch]
    require(set(m)=={"schema-version","package","os","needs","wants","components","offers"} and m["schema-version"]==1,"Unexpected manifest schema")
    require(m["package"]["id"]==identity and m["os"]=={"version":{"min":"2.0","target":"2.0"}},"Unexpected identity or OS range")
    require(m["components"]=={"interactive":[{"id":identity+".main","runtime-module":RUNTIME,"launch-type":"singleton","categories":["com.amazon.category.main"]}]},"Unexpected component")
    validate_permissions(m["needs"],{"module":NEEDS})
    validate_permissions(m["wants"],{k:v for k,v in WANTS.items() if not minimal_network or k!="module"})
    validate_permissions(m["offers"],{"service":{"com.amazon.gipc.uuid.*"}})

def validate_elf(data,arch):
    kind,machine=ELF[arch]
    require(len(data)>=64 and data[:4]==b"\x7fELF" and data[4:7]==bytes((kind,1,1)) and int.from_bytes(data[16:18],"little")==3 and int.from_bytes(data[18:20],"little")==machine,"Wrong ELF architecture or type")

def validate_bundle(data):
    for marker in (b"ImmichScopedTransport",b"immich-image-store-v1",b"login-disabled-note",b"setup-login-locked"):
        require(marker in data,"Missing expected bundle marker")
    for marker in (b"IMMICH_OFFLINE_NAV",b"IMMICH_TRANSPORT_PROBE",b"IMMICH_PRODUCTION_SCOPED_CHECK",b"synthetic-navigation-a",b"immich-vega-synthetic-network-test"):
        require(marker not in data,"Unexpected diagnostic marker")

def run(*args):
    return subprocess.run(["vega","exec","vpt",*map(str,args)],check=True,capture_output=True,text=True,timeout=60).stdout

def verify(pkg,library,arch,minimal_network=False):
    before=sha(pkg)
    validation=run("validate",pkg)
    require("ABI validation passed" in validation,"Missing VPT ABI success")
    validate_list(run("show-contents",pkg),arch)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        names={"manifest.toml":"manifest.toml",f"lib/{arch}/libImmichScopedTransport.so":"lib.so",
               "assets/immich-public-ca.pem":"ca.pem","assets/immich-demo.mp4":"demo.mp4","bundle/index.bundle":"index.bundle"}
        for path,name in names.items():run("dump",pkg,path,"--dest-path",tmp/name)
        validate_manifest(tomllib.loads((tmp/"manifest.toml").read_text()),arch,minimal_network)
        data=(tmp/"lib.so").read_bytes()
        validate_elf(data,arch)
        require(sha(tmp/"lib.so")==sha(library),"Native library differs from exact build")
        require(b"/tmp/immich-image-store-v1" in data and b"/pkg/assets/immich-public-ca.pem" in data,"Native storage/trust markers missing")
        require(b"transport-probe-ca.pem" not in data and b"immich-vega-synthetic-network-test" not in data,"Diagnostic native markers present")
        require(sha(tmp/"ca.pem")==CA and sha(tmp/"demo.mp4")==DEMO,"Pinned asset mismatch")
        validate_bundle((tmp/"index.bundle").read_bytes())
    require(sha(pkg)==before,"Package changed during inspection")
    return {"architecture":arch,"identity":MINIMAL_ID if minimal_network else IDENTITIES[arch],"package_sha256":before,
            "library_sha256":sha(library),"status":"candidate layout and VPT ABI passed; not release approval"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("package",type=Path);p.add_argument("library",type=Path)
    p.add_argument("--arch",choices=IDENTITIES,required=True)
    p.add_argument("--minimal-network",action="store_true")
    args=p.parse_args()
    print(json.dumps(verify(args.package,args.library,args.arch,args.minimal_network),indent=2))
