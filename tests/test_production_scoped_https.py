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
import time
from queue import Queue
from test_managed_worker_https import observe_peer_end
import zlib
from test_native_https import cert

def png(rgb,width=1,height=1):
    def chunk(kind,data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,8,2,0,0,0))
            +chunk(b"IDAT",zlib.compress((b"\0"+bytes(rgb)*width)*height))+chunk(b"IEND",b""))

def main(executable):
    images={"synthetic-a":png((0,100,255)),"synthetic-b":png((255,100,0))}
    wide=png((0,100,255),1025,1)
    events=[]
    partial_events=Queue()
    peer_events=Queue()
    lock=threading.Lock()
    class Server(ThreadingHTTPServer):
        def handle_error(self,request,address):
            # A rejected TLS connection may reset the peer before any HTTP.
            if isinstance(sys.exc_info()[1],(ConnectionResetError,BrokenPipeError,ssl.SSLError)):
                return
            with lock:events.append(("unexpected handler failure",))
            super().handle_error(request,address)
    asset="/api/assets/12345678-1234-4234-8234-000000000002/thumbnail?size="
    def fixture_asset(suffix,size="thumbnail"):
        return f"/api/assets/12345678-1234-4234-8234-00000000000{suffix}/thumbnail?size={size}"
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
            partial="/api/assets/12345678-1234-4234-8234-000000000010/thumbnail?size="
            if self.server.role=="source" and key=="synthetic-a" and self.path in (partial+"thumbnail",partial+"preview"):
                data=images[key][:32]
                self.send_response(200)
                self.send_header("Content-Type","image/png")
                self.send_header("Content-Length","65536")
                self.send_header("Connection","close")
                self.end_headers()
                self.wfile.write(data);self.wfile.flush()
                start=time.monotonic()
                partial_events.put((self.path,len(data)))
                self.connection.settimeout(6)
                peer_events.put((self.path,observe_peer_end(self.connection),time.monotonic()-start))
                return
            status,data,mime,location=200,b"{}","application/json",None
            if self.server.role!="source" or key not in images:
                status=403
            elif self.path=="/api/albums":
                status,location=302,sink
            elif self.path in (asset+"thumbnail",asset+"preview"):
                data,mime=images[key],"image/png"
            elif self.path==fixture_asset(3):
                status,data,mime=403,b"synthetic error body","text/plain"
            elif self.path==fixture_asset(4):
                data,mime=b"<html>not an image</html>","text/html"
            elif self.path==fixture_asset(5):
                status,data,mime=204,b"","image/png"
            elif self.path==fixture_asset(6):
                data,mime=b"x"*(512*1024+1),"image/png"
            elif self.path==fixture_asset(7):
                status,location=302,origin+asset+"thumbnail"
            elif self.path==fixture_asset(8):
                data,mime=b"not a PNG container","image/png"
            elif self.path in (fixture_asset(9),fixture_asset(9,"preview")):
                data,mime=wide,"image/png"
            elif self.path==fixture_asset(8,"preview"):
                # Header deliberately exceeds the pixel budget without
                # needing a large decoded fixture. Compressed data is fake.
                altered=bytearray(images[key])
                altered[16:24]=struct.pack(">II",4096,2049)
                altered[29:33]=struct.pack(">I",zlib.crc32(altered[12:29])&0xffffffff)
                data,mime=bytes(altered),"image/png"
            elif self.path=="/api/people?withHidden=false&size=12&page=1":
                status,data,mime=403,b"synthetic private metadata error","application/json"
            elif self.path=="/api/people?withHidden=false&size=12&page=2":
                data,mime=b"<html>not metadata</html>","text/html"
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
            partial="/api/assets/12345678-1234-4234-8234-000000000010/thumbnail?size="
            with subprocess.Popen([executable,str(tmp/"private"),origin,mismatch,str(bundle),str(wrong),
                            *(hashlib.sha256(v).hexdigest() for v in images.values()),hashlib.sha256(wide).hexdigest()],
                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) as process:
                try:
                    for size in ("thumbnail","preview"):
                        assert partial_events.get(timeout=12)==(partial+size,32)
                        process.stdin.write("partial-ready\n");process.stdin.flush()
                        path,closed,elapsed=peer_events.get(timeout=6)
                        # Must observe peer end before the 4s transport deadline.
                        assert path==partial+size and closed and 0<=elapsed<3.5,(path,closed,elapsed)
                        print(f"PASS independent {size} partial TLS peer closure: {elapsed:.3f}s")
                    output,error=process.communicate(timeout=10)
                    assert process.returncode==0,(output,error)
                    print(output.strip())
                    assert partial_events.empty() and peer_events.empty()
                finally:
                    if process.poll() is None:
                        process.kill();process.communicate()
            expected=[
                ("GET","/api/server/version","synthetic-a",b""),
                ("POST","/api/search/metadata","synthetic-a",b"{}"),
                ("GET","/api/albums","synthetic-a",b""),
                ("GET",asset+"thumbnail","synthetic-a",b""),
                ("GET",asset+"preview","synthetic-a",b""),
                ("GET",asset+"thumbnail","synthetic-b",b""),
            ]
            expected.extend(("GET",fixture_asset(3+i%7),"synthetic-a",b"") for i in range(14))
            expected.extend([
                ("GET",asset+"thumbnail","synthetic-a",b""),
                ("GET","/api/people?withHidden=false&size=12&page=1","synthetic-a",b""),
                ("GET","/api/people?withHidden=false&size=12&page=2","synthetic-a",b""),
                ("GET","/api/server/version","synthetic-a",b""),
                ("GET",fixture_asset(9,"preview"),"synthetic-a",b""),
                ("GET",fixture_asset(8,"preview"),"synthetic-a",b""),
                ("GET",partial+"thumbnail","synthetic-a",b""),
                ("GET",asset+"thumbnail","synthetic-a",b""),
                ("GET",asset+"preview","synthetic-a",b""),
                ("GET",partial+"preview","synthetic-a",b""),
                ("GET",asset+"thumbnail","synthetic-b",b""),
            ])
            with lock:
                assert events==[("source",*event,False) for event in expected],events
            print("PASS independent HTTPS fixture: 31 exact authenticated requests, no cookies, no redirect sink or wrong-host HTTP request")
        finally:
            for server in servers:server.shutdown();server.server_close()
if __name__=="__main__":main(sys.argv[1])
