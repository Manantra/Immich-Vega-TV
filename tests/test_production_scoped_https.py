#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Host-only integration of scoped ownership with the real TLS worker."""
import hashlib
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import zlib
from test_native_https import cert

def png(rgb):
    def chunk(kind,data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))
            +chunk(b"IDAT",zlib.compress(b"\0"+bytes(rgb)))+chunk(b"IEND",b""))

def main(executable):
    images={"synthetic-a":png((0,100,255)),"synthetic-b":png((255,100,0))}
    events=[]
    lock=threading.Lock()
    class Server(ThreadingHTTPServer):
        def handle_error(self,request,address):
            # A rejected TLS connection may reset the peer before any HTTP.
            if isinstance(sys.exc_info()[1],(ConnectionResetError,BrokenPipeError,ssl.SSLError)):
                return
            with lock:events.append(("unexpected handler failure",))
            super().handle_error(request,address)
    asset="/api/assets/12345678-1234-4234-8234-000000000002/thumbnail?size="
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def do_GET(self):self.handle_request()
        def do_POST(self):self.handle_request()
        def handle_request(self):
            key=self.headers.get("x-api-key")
            body=self.rfile.read(int(self.headers.get("Content-Length","0")))
            with lock:
                events.append((self.server.role,self.command,self.path,key,body,
                               bool(self.headers.get("Cookie") or self.headers.get("Authorization"))))
            status,data,mime,location=200,b"{}","application/json",None
            if self.server.role!="source" or key not in images:
                status=403
            elif self.path=="/api/albums":
                status,location=302,sink
            elif self.path in (asset+"thumbnail",asset+"preview"):
                data,mime=images[key],"image/png"
            self.send_response(status)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Set-Cookie","synthetic=yes; Secure")
            if location:self.send_header("Location",location)
            self.end_headers();self.wfile.write(data)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        key,ca=cert(tmp,"source","IP:127.0.0.1")
        key2,wronghost=cert(tmp,"wronghost","DNS:localhost")
        _,wrong=cert(tmp,"untrusted","IP:127.0.0.1")
        bundle=tmp/"bundle.pem";bundle.write_bytes(ca.read_bytes()+wronghost.read_bytes())
        servers=[]
        try:
            for role,identity in (("source",(ca,key)),("wronghost",(wronghost,key2)),("sink",None)):
                server=Server(("127.0.0.1",0),Handler)
                server.role=role
                if identity:
                    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                    ctx.load_cert_chain(*identity)
                    server.socket=ctx.wrap_socket(server.socket,server_side=True)
                servers.append(server)
                threading.Thread(target=server.serve_forever,daemon=True).start()
            origin=f"https://127.0.0.1:{servers[0].server_port}"
            mismatch=f"https://127.0.0.1:{servers[1].server_port}"
            sink=f"http://127.0.0.1:{servers[2].server_port}/sink"
            subprocess.run([executable,str(tmp/"private"),origin,mismatch,str(bundle),str(wrong),
                            *(hashlib.sha256(v).hexdigest() for v in images.values())],check=True,timeout=30)
            expected=[
                ("GET","/api/server/version","synthetic-a",b""),
                ("POST","/api/search/metadata","synthetic-a",b"{}"),
                ("GET","/api/albums","synthetic-a",b""),
                ("GET",asset+"thumbnail","synthetic-a",b""),
                ("GET",asset+"preview","synthetic-a",b""),
                ("GET",asset+"thumbnail","synthetic-b",b""),
            ]
            with lock:
                assert events==[("source",*event,False) for event in expected],events
            print("PASS independent HTTPS fixture: six exact authenticated requests, no cookies, no redirect sink or wrong-host HTTP request")
        finally:
            for server in servers:server.shutdown();server.server_close()
if __name__=="__main__":main(sys.argv[1])
