#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Fixed synthetic HTTPS fixture for the scoped native bridge."""
import argparse
import functools
import hashlib
import json
from pathlib import Path
from http.server import ThreadingHTTPServer
import ssl
import struct
import zlib
from vega_response_cancel_fixture import Handler, PORT, KEY, read_events
from vega_managed_render_fixture import picture

IDS=tuple("12345678-1234-4234-8234-"+str(i).zfill(12) for i in range(2,14))
@functools.lru_cache(maxsize=12)
def thumbnail(i):
    if i not in range(12):raise ValueError("Invalid thumbnail index")
    size=250
    def chunk(kind,data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
    row=b"\0"+bytes((n//3+17*i+(n%3)*53)%256 for n in range(size*3))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",size,size,8,2,0,0,0))+
            chunk(b"IDAT",zlib.compress(row*size,0))+chunk(b"IEND",b""))
def route(i,quality):
    if i not in range(12) or quality not in ("thumbnail","preview") or (quality=="preview" and i>1):
        raise ValueError("Invalid image route")
    return "/api/assets/"+IDS[i]+"/thumbnail?size="+quality
def image(i,quality):
    route(i,quality)
    return thumbnail(i) if quality=="thumbnail" else picture(i,720)
def event(i,quality):
    return {"event":"image","path":route(i,quality),"bytes":len(image(i,quality)),
            "synthetic_key":True,"cookie_present":False}
VERSION={"event":"recovery","synthetic_key":True,"cookie_present":False}
def expected():
    return [VERSION,*[event(i,"thumbnail") for i in range(12)],VERSION,
            event(0,"preview"),event(1,"preview"),event(0,"thumbnail")]
def expected_render(*,rounds=1):
    if type(rounds) is not int or rounds not in (1,6):raise ValueError("Invalid scoped render workload")
    gallery=[event(i,"thumbnail") for i in range(12)]
    return [VERSION,*gallery,VERSION,*([event(0,"preview"),event(1,"preview"),*gallery]*rounds)]
def expected_thumbnail_viewer():
    gallery=[event(i,"thumbnail") for i in range(12)]
    return [VERSION,*gallery,VERSION,*([event(0,"thumbnail"),event(1,"thumbnail"),*gallery]*6)]
def verify_thumbnail_viewer(path):
    if read_events(path)!=expected_thumbnail_viewer():raise ValueError("Unexpected scoped thumbnail viewer sequence")
def expected_focus():
    gallery=[event(i,"thumbnail") for i in (0,1,11,10)]
    return [VERSION,*gallery,VERSION,*([event(0,"preview"),event(1,"preview"),*gallery]*6)]
def verify_focus(path):
    if read_events(path)!=expected_focus():raise ValueError("Unexpected scoped focus window sequence")
def expected_navigation():
    first=list(range(12))
    returned=[2,*[i for i in first if i!=2]]
    return [event(i,"thumbnail") for i in [*first,1,0,1,2,*returned]]
def verify_navigation(path):
    if read_events(path)!=expected_navigation():raise ValueError("Unexpected scoped navigation sequence")
def verify_render(path,*,rounds=1):
    if read_events(path)!=expected_render(rounds=rounds):raise ValueError("Unexpected scoped gallery rendering sequence")
def verify(path):
    if read_events(path)!=expected():raise ValueError("Unexpected scoped fixture sequence")
class ScopedHandler(Handler):
    def do_GET(self):
        if self.path=="/api/server/version":return super().do_GET()
        routes={route(i,"thumbnail"):(i,"thumbnail") for i in range(12)}
        routes.update({route(i,"preview"):(i,"preview") for i in range(2)})
        if self.path not in routes or self.headers.get("x-api-key")!=KEY or self.headers.get("Cookie") or self.headers.get("Content-Length","0")!="0":
            print(json.dumps({"event":"unexpected"}),flush=True);self.send_error(400);return
        i,quality=routes[self.path];data=image(i,quality)
        print(json.dumps(event(i,quality)),flush=True)
        self.send_response(200);self.send_header("Content-Type","image/png")
        self.send_header("Content-Length",str(len(data)));self.send_header("Connection","close");self.end_headers()
        try:self.wfile.write(data);self.wfile.flush()
        except (BrokenPipeError,ConnectionResetError,ssl.SSLEOFError):
            print(json.dumps({"event":"unexpected_image_end"}),flush=True);raise
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("constants","serve","verify"))
    parser.add_argument("path",type=Path)
    args=parser.parse_args()
    if args.mode=="verify":verify(args.path);return
    if args.mode=="constants":
        if args.path.exists():raise ValueError("Refusing to overwrite constants")
        rows=[]
        for i in range(12):
            data=thumbnail(i)
            row={"id":IDS[i],"thumbnail":{"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}}
            if i<2:
                data=image(i,"preview");row["preview"]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
            rows.append(row)
        args.path.write_text("export const images="+json.dumps(rows)+" as const;\n")
    else:
        with ThreadingHTTPServer(("127.0.0.1",PORT),ScopedHandler) as server:
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(args.path/"server.pem",args.path/"server.key")
            server.socket=ctx.wrap_socket(server.socket,server_side=True)
            print("READY",flush=True);server.serve_forever()
if __name__=="__main__":main()
