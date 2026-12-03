#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Three distinct equal-size synthetic PNGs, using existing fixed probe endpoints."""
import argparse
import functools
import hashlib
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import ssl
import struct
import zlib
from vega_managed_image_fixture import FIRST, route, fingerprint
from vega_managed_formats_fixture import JPEG, WEBP
from vega_response_cancel_fixture import Handler, PORT, KEY, read_events

IDS=(FIRST,JPEG,WEBP)
ORDER=(0,1,2,0,1,2)
@functools.lru_cache(maxsize=3)
def picture(index):
    if index not in range(3):raise ValueError("Invalid fixture index")
    def chunk(kind,data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
    # Three visibly different RGB patterns, uncompressed DEFLATE, same dimensions.
    row=b"\0"+bytes(((n//3+index*73) if n%3==index else (n//12+index*31))%256 for n in range(3072))
    raw=row*1024
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1024,1024,8,2,0,0,0))+
            chunk(b"IDAT",zlib.compress(raw,0))+chunk(b"IEND",b""))

def event(index):
    return {"event":"render","path":route(IDS[index],"preview"),"bytes":len(picture(index)),
            "synthetic_key":True,"cookie_present":False}

def verify(path,cycles=6):
    if cycles not in (6,12):raise ValueError("Unexpected cycle count")
    order=ORDER*(cycles//6)
    recovery={"event":"recovery","synthetic_key":True,"cookie_present":False}
    expected=[recovery,*[event(i) for i in order[:3]],recovery,*[event(i) for i in order[3:]]]
    if read_events(path)!=expected:raise ValueError("Unexpected rendering fixture sequence")

class RenderHandler(Handler):
    def do_GET(self):
        if self.path=="/api/server/version":return super().do_GET()
        paths=[route(i,"preview") for i in IDS]
        if self.path not in paths or self.headers.get("x-api-key")!=KEY or self.headers.get("Cookie") or self.headers.get("Content-Length","0")!="0":
            print(json.dumps({"event":"unexpected"}),flush=True);self.send_error(400);return
        index=paths.index(self.path)
        data=picture(index)
        print(json.dumps(event(index)),flush=True)
        self.send_response(200)
        self.send_header("Content-Type","image/png")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Connection","close")
        self.end_headers()
        try:
            self.wfile.write(data);self.wfile.flush()
        except (BrokenPipeError,ConnectionResetError,ssl.SSLEOFError):
            print(json.dumps({"event":"unexpected_image_end"}),flush=True)
            raise

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("constants","file-constants","serve"))
    parser.add_argument("path",type=Path)
    args=parser.parse_args()
    images=[picture(i) for i in range(3)]
    assert len(set(map(len,images)))==1 and 2*1024*1024<len(images[0])<6*1024*1024
    assert len(set(images))==3
    if args.mode in ("constants","file-constants"):
        if args.path.exists():raise ValueError("Refusing to overwrite constants")
        rows=[{"id":id,**fingerprint(data)} if args.mode=="constants" else {"id":id,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()} for id,data in zip(IDS,images)]
        args.path.write_text("export const images="+json.dumps(rows)+" as const;\n")
    else:
        with ThreadingHTTPServer(("127.0.0.1",PORT),RenderHandler) as server:
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(args.path/"server.pem",args.path/"server.key")
            server.socket=ctx.wrap_socket(server.socket,server_side=True)
            print("READY",flush=True);server.serve_forever()

if __name__=="__main__":main()
