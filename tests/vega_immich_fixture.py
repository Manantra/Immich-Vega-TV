#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Loopback-only synthetic Immich-compatible fixture, not an actual Immich server."""
import argparse
import json
import ssl
import struct
import zlib
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY="immich-vega-synthetic-network-test"
ALBUM="12345678-1234-4234-8234-123456789001"
PHOTO="12345678-1234-4234-8234-123456789002"
PORT=18786

def png():
    def chunk(name, data):
        return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data)&0xffffffff)
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",96,54,8,2,0,0,0))
            +chunk(b"IDAT",zlib.compress(b"".join(b"\x00"+bytes([50,y+50,150])*96 for y in range(54))))
            +chunk(b"IEND",b""))

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def do_GET(self): self.handle_fixture()
    def do_POST(self): self.handle_fixture()
    def handle_fixture(self):
        self.connection.settimeout(4)
        path=self.path
        method=self.command
        good=self.headers.get("x-api-key")==KEY and not self.headers.get("Cookie")
        length=self.headers.get("Content-Length","0")
        valid=length.isdecimal() and int(length)<=16384
        data=self.rfile.read(int(length)) if valid else b""
        status=200
        mime="application/json"
        result={}
        if not good or not valid: status=403
        elif method=="GET" and not data and path=="/api/server/version": result={"major":3}
        elif method=="GET" and not data and path=="/api/albums":
            result=[{"id":ALBUM,"albumName":"Synthetic album","assetCount":1,"albumThumbnailAssetId":PHOTO}]
        elif method=="POST" and path=="/api/search/metadata":
            try: body=json.loads(data)
            except ValueError: body=None
            if body!={"albumIds":[ALBUM],"type":"IMAGE","page":1,"size":50}: status=400
            else: result={"assets":{"items":[{"id":PHOTO,"type":"IMAGE","originalFileName":"Synthetic.png"}],"nextPage":None}}
        elif method=="GET" and not data and path in [f"/api/assets/{PHOTO}/thumbnail?size={size}" for size in ("thumbnail","preview")]:
            mime="image/png";result=png()
        else: status=404
        case=path if status==200 else "unexpected"
        print(json.dumps({"case":case,"method":method,"status":status,"synthetic_key":good}),flush=True)
        payload=result if isinstance(result,bytes) else json.dumps(result).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(payload)))
        self.end_headers();self.wfile.write(payload)

def verify(log):
    lines=log.read_text().splitlines()
    expected=[("/api/server/version","GET"),("/api/albums","GET"),("/api/search/metadata","POST"),
        (f"/api/assets/{PHOTO}/thumbnail?size=thumbnail","GET"),
        (f"/api/assets/{PHOTO}/thumbnail?size=preview","GET")]
    if not lines or lines[0]!="READY": raise ValueError("fixture not ready")
    events=[json.loads(line) for line in lines[1:]]
    if [(e["case"],e["method"]) for e in events]!=expected or not all(e["status"]==200 and e["synthetic_key"] is True for e in events):
        raise ValueError("unexpected fixture sequence")
    print("PASS exact five authenticated fixture requests")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["serve","verify"])
    p.add_argument("path",type=Path)
    args=p.parse_args()
    if args.mode=="verify": verify(args.path)
    else:
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(args.path/"server.pem",args.path/"server.key")
        with ThreadingHTTPServer(("127.0.0.1",PORT),Handler) as server:
            server.socket=ctx.wrap_socket(server.socket,server_side=True)
            print("READY",flush=True);server.serve_forever()
