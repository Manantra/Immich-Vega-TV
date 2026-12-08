#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Offline certificate admission for a proposed synthetic Vega HTTPS endpoint."""
import argparse
import importlib.util
import ipaddress
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import time

spec=importlib.util.spec_from_file_location("public_ca",Path(__file__).with_name("stage-public-ca.py"))
public_ca=importlib.util.module_from_spec(spec)
spec.loader.exec_module(public_ca)
CERT=re.compile(rb"-----BEGIN CERTIFICATE-----\r?\n[A-Za-z0-9+/=\r\n]+-----END CERTIFICATE-----")
RESERVED={"test","invalid","localhost","local","example","onion","arpa","internal"}

def hostname(value):
    if not isinstance(value,str) or len(value)>253 or value!=value.lower() or "." not in value:
        raise ValueError("Require a canonical DNS hostname")
    labels=value.split(".")
    if any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",label) for label in labels):
        raise ValueError("Invalid DNS hostname")
    if labels[-1] in RESERVED or labels[-1].isdigit() or any(
            value==base or value.endswith("."+base) for base in ("example.com","example.net","example.org")):
        raise ValueError("Reserved or nonpublic DNS name")
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return value
    raise ValueError("Require DNS identity, not IP")

def read_regular(path,limit):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or not 1<=st.st_size<=limit:
            raise ValueError("Invalid certificate input file")
        with os.fdopen(fd,"rb",closefd=False) as f:
            data=f.read(limit+1)
        if len(data)!=st.st_size or len(data)>limit:
            raise ValueError("Certificate input changed")
        return data
    finally:
        os.close(fd)

def certificate_only(data,single=False):
    matches=list(CERT.finditer(data))
    if not matches or len(matches)>10 or (single and len(matches)!=1):
        raise ValueError("Unexpected number of certificates")
    end=0
    for m in matches:
        if data[end:m.start()].strip():
            raise ValueError("Unexpected non-certificate material")
        end=m.end()
    if data[end:].strip():
        raise ValueError("Unexpected non-certificate material")
    return b"\n".join(m.group() for m in matches)+b"\n"

def verify_chain(openssl,host,ca,leaf,chain=None,*,now=None):
    """Purely local chain verification; callers of the CLI must pin CA bytes."""
    version=subprocess.run([openssl,"version"],capture_output=True,timeout=5,check=True)
    if not version.stdout.startswith(b"OpenSSL 3."):
        raise ValueError("OpenSSL 3 required for isolated CA-store verification")
    leaf=certificate_only(leaf,single=True)
    chain=certificate_only(chain) if chain is not None else None
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        ca_file=tmp/"ca.pem";ca_file.write_bytes(ca)
        leaf_file=tmp/"leaf.pem";leaf_file.write_bytes(leaf)
        args=[openssl,"verify","-no-CApath","-no-CAstore","-CAfile",str(ca_file),
              "-purpose","sslserver","-verify_hostname",host]
        if chain is not None:
            chain_file=tmp/"chain.pem";chain_file.write_bytes(chain)
            args+=["-untrusted",str(chain_file)]
        moment=int(time.time()) if now is None else now
        for offset in (0,86400):
            result=subprocess.run([*args,"-attime",str(moment+offset),str(leaf_file)],
                                  capture_output=True,timeout=10)
            if result.returncode:
                raise ValueError("Certificate chain/hostname/validity verification failed")

def check(host,ca_file,leaf_file,chain_file=None,*,openssl="openssl"):
    host=hostname(host)
    ca=read_regular(ca_file,1024*1024)
    public_ca.verify(ca)
    leaf=read_regular(leaf_file,64*1024)
    chain=read_regular(chain_file,256*1024) if chain_file else None
    verify_chain(openssl,host,ca,leaf,chain)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hostname",required=True)
    parser.add_argument("--ca",required=True,type=Path)
    parser.add_argument("--leaf",required=True,type=Path)
    parser.add_argument("--chain",type=Path)
    parser.add_argument("--openssl",default="openssl")
    args=parser.parse_args()
    try:
        check(args.hostname,args.ca,args.leaf,args.chain,openssl=args.openssl)
    except (ValueError,OSError,subprocess.SubprocessError) as error:
        # Never output certificate contents, paths, or subprocess diagnostics.
        message=str(error) if isinstance(error,ValueError) else "Local certificate verification unavailable"
        raise SystemExit("FAIL: "+message)
    print("PASS offline public-CA identity and chain (now and +24h); no reachability or ownership proof")

if __name__=="__main__":main()
