#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Isolated image transfer fixture. Generated valid RGB PNGs, no private data."""
import argparse
import base64
import functools
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import ssl
import struct
import zlib
from vega_response_cancel_fixture import Handler, PORT, KEY, read_events, verify_partial

FIRST="12345678-1234-4234-8234-123456789002"
SECOND="12345678-1234-4234-8234-123456789003"
def route(id, size):
    return f"/api/assets/{id}/thumbnail?size={size}"

@functools.lru_cache(maxsize=3)
def png(width,height):
    def chunk(kind,data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
    row=b"\0"+bytes((n%256 for n in range(width*3)))
    raw=row*height
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,8,2,0,0,0))+
            chunk(b"IDAT",zlib.compress(raw,0))+chunk(b"IEND",b""))

def fingerprint(data):
    encoded=base64.b64encode(data)
    h=2166136261
    for byte in encoded:
        h=((h^byte)*16777619)&0xffffffff
    return {"length":len(encoded),"hash":h}

def image_data(path):
    if path in (route(FIRST,"thumbnail"),route(SECOND,"thumbnail")):
        return png(32,24)
    if path==route(FIRST,"preview"):return png(1024,1024)
    if path==route(SECOND,"preview"):return png(1536,1536)
    return None

def fixture_event(path):
    return {"event":"image","path":path,"bytes":len(image_data(path)),
            "synthetic_key":True,"cookie_present":False}

class ImageHandler(Handler):
    def do_GET(self):
        data=image_data(self.path)
        if data is None:
            super().do_GET()
            return
        if self.headers.get("x-api-key")!=KEY or self.headers.get("Cookie") or self.headers.get("Content-Length","0")!="0":
            print(json.dumps({"event":"unexpected"}),flush=True)
            self.send_error(400)
            return
        # Log request arrival before returning the body, so ordering does not
        # depend on host handler scheduling after the client's next request.
        print(json.dumps(fixture_event(self.path)),flush=True)
        self.send_response(200)
        self.send_header("Content-Type","image/png")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Connection","close")
        self.end_headers()
        try:
            for offset in range(0,len(data),16384):
                self.wfile.write(data[offset:offset+16384])
            self.wfile.flush()
        except (BrokenPipeError,ConnectionResetError,ssl.SSLEOFError):
            if self.path!=route(SECOND,"preview"):
                print(json.dumps({"event":"unexpected_image_end"}),flush=True)
                raise

def verify(path):
    events=read_events(path)
    recovery={"event":"recovery","synthetic_key":True,"cookie_present":False}
    expected=[fixture_event(route(FIRST,"thumbnail")),recovery,
              fixture_event(route(SECOND,"thumbnail")),fixture_event(route(FIRST,"preview")),
              fixture_event(route(SECOND,"preview")),fixture_event(route(SECOND,"thumbnail"))]
    if len(events)!=len(expected)+3 or events[2]!=recovery or events[3:]!=expected:
        raise ValueError("Unexpected image fixture event sequence")
    verify_partial(events[0],events[1])
    print("PASS: authenticated image requests, foreground priority and fallback order",flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("serve","verify","constants"))
    parser.add_argument("path",type=Path)
    args=parser.parse_args()
    if args.mode=="verify":verify(args.path)
    elif args.mode=="constants":
        values={"thumbnail":fingerprint(png(32,24)),"preview":fingerprint(png(1024,1024))}
        if args.path.exists():raise ValueError("Refusing to overwrite constants")
        args.path.write_text("export const expected="+json.dumps(values)+" as const;\n")
    else:
        # Precompute before readiness to keep generation out of request timings.
        assert len(png(32,24))<2*1024*1024<len(png(1024,1024))<6*1024*1024<len(png(1536,1536))
        with ThreadingHTTPServer(("127.0.0.1",PORT),ImageHandler) as server:
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(args.path/"server.pem",args.path/"server.key")
            server.socket=ctx.wrap_socket(server.socket,server_side=True)
            print("READY",flush=True)
            server.serve_forever()

if __name__=="__main__":main()
