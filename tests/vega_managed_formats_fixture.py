#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic PNG/JPEG/WebP fixture using standard format encoders."""
import argparse
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import ssl
import subprocess
from vega_managed_image_fixture import (ImageHandler, FIRST, SECOND, route, png,
    fingerprint, fixture_event, PORT, KEY, read_events, verify_partial)

JPEG="12345678-1234-4234-8234-123456789004"
WEBP="12345678-1234-4234-8234-123456789005"
FORMATS={route(JPEG,"preview"):("image/jpeg","fixture.jpg"),
         route(WEBP,"preview"):("image/webp","fixture.webp")}
WIDTH,HEIGHT=1920,1080

def prepare(directory):
    paths=[directory/name for _,name in FORMATS.values()]
    if any(p.exists() for p in paths):
        raise ValueError("Refusing to overwrite fixture images")
    source=directory/"format-source.ppm"
    if source.exists():raise ValueError("Existing fixture source")
    row=bytes((n%256 for n in range(WIDTH*3)))
    source.write_bytes(f"P6\n{WIDTH} {HEIGHT}\n255\n".encode()+row*HEIGHT)
    try:
        subprocess.run(["cjpeg","-quality","90","-outfile",str(paths[0]),str(source)],check=True,timeout=30)
        subprocess.run(["cwebp","-quiet","-q","90",str(source),"-o",str(paths[1])],check=True,timeout=30)
    finally:
        source.unlink()
    # Decode independently on the host. The actual display check is on Vega.
    for decoder,path,args in (("djpeg",paths[0],["-ppm"]),("dwebp",paths[1],["-ppm"])):
        if decoder=="djpeg":
            output=subprocess.check_output([decoder,*args,str(path)],timeout=30)
        else:
            output=subprocess.check_output([decoder,"-quiet",str(path),*args,"-o","-"],timeout=30)
        if not output.startswith(f"P6\n{WIDTH} {HEIGHT}\n255\n".encode()):
            raise ValueError("Unexpected decoded dimensions")
    load(directory)

def load(directory):
    result={path:(mime,(directory/name).read_bytes()) for path,(mime,name) in FORMATS.items()}
    for mime,data in result.values():
        if not 0<len(data)<=6*1024*1024:raise ValueError("Unexpected fixture size")
        if mime=="image/jpeg" and not(data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9")):
            raise ValueError("Invalid JPEG markers")
        if mime=="image/webp" and not(data[:4]==b"RIFF" and data[8:12]==b"WEBP"):
            raise ValueError("Invalid WebP markers")
    return result

def format_event(path,mime,data):
    return {"event":"format","path":path,"mime":mime,"bytes":len(data),
            "synthetic_key":True,"cookie_present":False}

class FormatHandler(ImageHandler):
    def do_GET(self):
        item=self.server.formats.get(self.path)
        if item is None:return super().do_GET()
        if self.headers.get("x-api-key")!=KEY or self.headers.get("Cookie") or self.headers.get("Content-Length","0")!="0":
            print(json.dumps({"event":"unexpected"}),flush=True)
            self.send_error(400)
            return
        mime,data=item
        print(json.dumps(format_event(self.path,mime,data)),flush=True)
        self.send_response(200)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Connection","close")
        self.end_headers()
        self.wfile.write(data)
        self.wfile.flush()

def verify(path,directory):
    events=read_events(path)
    recovery={"event":"recovery","synthetic_key":True,"cookie_present":False}
    expected=[recovery,fixture_event(route(FIRST,"thumbnail")),recovery,
              fixture_event(route(SECOND,"thumbnail")),fixture_event(route(FIRST,"preview")),
              fixture_event(route(SECOND,"preview")),fixture_event(route(SECOND,"thumbnail")),
              *[format_event(p,m,d) for p,(m,d) in load(directory).items()]]
    if len(events)!=len(expected)+2 or events[2:]!=expected:
        raise ValueError("Unexpected authenticated formats request sequence")
    verify_partial(events[0],events[1])
    print("PASS: PNG, JPEG and WebP request sequence, authentication and fallback",flush=True)

def verify_memory_labels(labels):
    if labels!=["baseline","png","jpeg","webp","cleared"]:
        raise ValueError("Unexpected memory phase sequence")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("prepare","serve","constants"))
    parser.add_argument("directory",type=Path)
    parser.add_argument("output",type=Path,nargs="?")
    args=parser.parse_args()
    if args.mode=="prepare":prepare(args.directory)
    elif args.mode=="constants":
        if args.output is None or args.output.exists():raise ValueError("Require new constants path")
        values={"thumbnail":fingerprint(png(32,24)),"preview":fingerprint(png(1024,1024)),
                **{mime.split("/")[1]:fingerprint(data) for mime,data in load(args.directory).values()}}
        args.output.write_text("export const expected="+json.dumps(values)+" as const;\n")
    else:
        with ThreadingHTTPServer(("127.0.0.1",PORT),FormatHandler) as server:
            server.formats=load(args.directory)
            assert len(png(1536,1536))>6*1024*1024
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(args.directory/"server.pem",args.directory/"server.key")
            server.socket=ctx.wrap_socket(server.socket,server_side=True)
            print("READY",flush=True)
            server.serve_forever()

if __name__=="__main__":main()
