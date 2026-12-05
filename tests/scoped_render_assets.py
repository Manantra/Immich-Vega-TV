#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Generate and validate the 96 named packaged PNGs for renderer controls."""
import argparse
from pathlib import Path
import tempfile
from vega_scoped_fixture import image

def assets():
    return [(f"ScopedG{r}T{i:02}.png",i,"thumbnail") for r in range(7) for i in range(12)]+[
        (f"ScopedV{i:02}.png",i%2,"preview") for i in range(12)]

def generate(directory):
    directory=Path(directory)
    names=assets()
    target=directory/"ScopedRenderAssets.ts"
    if target.exists() or any((directory/name).exists() for name,_,_ in names):
        raise ValueError("Refusing to overwrite generated assets")
    for name,i,q in names:(directory/name).write_bytes(image(i,q))
    def req(name):return f"require('./{name}')"
    rows=["["+ ",".join(req(name) for name,_,_ in names[r*12:(r+1)*12])+"]" for r in range(7)]
    target.write_text("export const galleryAssets:number[][]=["+",".join(rows)+"];\n"+
        "export const previewAssets:number[]=["+",".join(req(n) for n,_,_ in names[84:])+"];\n")

def verify_package(package,arch):
    from run_native_lifecycle_probe import command,verify_identity,PROBE
    result=command("vega","exec","vpt","validate",str(package),timeout=45)
    # Pure React Native package: VPT does not emit a native ABI success
    # marker when there are no packaged native libraries to validate.
    if "manifest validation found 0 errors" not in result or "dlopen usage" in result.lower():
        raise ValueError("Unexpected package validation")
    contents=command("vega","exec","vpt","show-contents",str(package)).splitlines()
    if any(x.startswith("lib/") or x.lower().endswith(".so") for x in contents):
        raise ValueError("Unexpected native library in renderer-only package")
    expected={"bundle/assets/"+n for n,_,_ in assets()}
    actual={x for x in contents if x.startswith("bundle/assets/Scoped") and x.endswith(".png")}
    if actual!=expected or any("libImmichTransport" in x or x.lower().endswith((".pem",".crt",".cer",".key",".p12",".pfx")) for x in contents):
        raise ValueError("Unexpected renderer assets, transport or certificate")
    with tempfile.TemporaryDirectory() as tmp:
        command("vega","exec","vpt","unpack",str(package),"--dest-path",tmp,timeout=45)
        root=Path(tmp)/Path(package).stem
        verify_identity((root/"manifest.toml").read_text(),PROBE)
        for name,i,q in assets():
            if (root/"bundle/assets"/name).read_bytes()!=image(i,q):raise ValueError("Asset bytes differ: "+name)
    print("PASS",arch,"all 96 packaged PNGs and diagnostic identity; no transport/CA",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path)
    generate(p.parse_args().directory)
