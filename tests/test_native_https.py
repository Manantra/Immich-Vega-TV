#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Host-only HTTPS security matrix. Uses temporary certificates and dummy keys."""
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = "immich-vega-synthetic-network-test"
events = []
lock = threading.Lock()

class Server(ThreadingHTTPServer):
    def handle_error(self, request, address):
        if not isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, ssl.SSLError)):
            super().handle_error(request, address)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
    def do_GET(self):
        self.handle_probe()
    def do_POST(self):
        self.handle_probe()
    def handle_probe(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length:
            self.rfile.read(length)
        with lock:
            events.append((self.path, self.command, self.headers.get("x-api-key") == KEY,
                           bool(self.headers.get("Cookie"))))
        status, body, headers = 200, b"{}", []
        if self.path.startswith("/redirect/"):
            _, _, kind, code = self.path.split("/")
            status = int(code)
            target = {"same": origin, "cross": second_origin, "downgrade": plain_origin}[kind]
            headers.append(("Location", target + "/sink"))
        elif self.path == "/cookie/set":
            headers.append(("Set-Cookie", "synthetic=yes; Path=/; Secure"))
        elif self.path == "/cookie/check" and self.headers.get("Cookie"):
            status = 400
        elif self.path == "/large":
            body = b"x" * 8192
        elif self.path == "/slow":
            time.sleep(2)
        elif self.path == "/anonymous" and any(self.headers.get(h) is not None
                                               for h in ("x-api-key", "Authorization", "Cookie")):
            status = 400
        elif self.path == "/direct" and self.headers.get("x-api-key") != KEY:
            status = 401
        try:
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            for name, value in headers:
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ssl.SSLError):
            pass

def cert(directory, name, san="DNS:localhost"):
    key, crt = directory / (name + ".key"), directory / (name + ".pem")
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-days", "1", "-subj", "/CN=localhost", "-addext",
                    "subjectAltName=" + san, "-keyout", str(key), "-out", str(crt)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return key, crt

def main(executable):
    global origin, second_origin, plain_origin
    with tempfile.TemporaryDirectory() as tmp:
        key, ca = cert(Path(tmp), "trusted")
        _, wrong_ca = cert(Path(tmp), "untrusted")
        key2, cert2 = cert(Path(tmp), "second", "IP:127.0.0.1")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(ca, key)
        context2 = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context2.load_cert_chain(cert2, key2)
        bundle = Path(tmp) / "bundle.pem"
        bundle.write_bytes(ca.read_bytes() + cert2.read_bytes())
        servers = []
        try:
            for tls_context in (context, context2, None):
                server = Server(("127.0.0.1", 0), Handler)
                if tls_context:
                    server.socket = tls_context.wrap_socket(server.socket, server_side=True)
                servers.append(server)
                threading.Thread(target=server.serve_forever, daemon=True).start()
            origin = f"https://localhost:{servers[0].server_port}"
            second_origin = f"https://127.0.0.1:{servers[1].server_port}"
            plain_origin = f"http://127.0.0.1:{servers[2].server_port}"
            checks = 0
            def check(path, expected, *, method="GET", base=origin, trust=bundle,
                      limit=4096, timeout=5000, cancel=-1, size=None):
                nonlocal checks
                output = subprocess.check_output([executable, base, path, str(trust), method,
                                                  str(limit), str(timeout), str(cancel)],
                                                 text=True, timeout=10,
                                                 env={**os.environ, "HTTPS_PROXY": "http://127.0.0.1:1",
                                                      "https_proxy": "http://127.0.0.1:1", "NO_PROXY": "",
                                                      "no_proxy": ""}).split()
                assert output[:2] == expected, (path, output, expected)
                if size is not None:
                    assert int(output[2]) == size, (path, output)
                checks += 1
            check("/direct", ["none", "200"], size=2)
            check("/anonymous", ["none", "200"], method="ANONYMOUS", size=2)
            check("/never", ["invalid_input", "0"], method="ANONYMOUS_WITH_KEY", size=0)
            check("/never", ["invalid_input", "0"], method="MISSING_KEY", size=0)
            check("/direct", ["none", "200"], base=second_origin, size=2)
            for scope in ("same", "cross", "downgrade"):
                for code in (301, 302, 303, 307, 308):
                    for method in ("GET", "POST"):
                        check(f"/redirect/{scope}/{code}", ["redirect", str(code)],
                              method=method, size=0)
            check("/cookie/pair", ["none", "200"])
            check("/direct", ["tls", "0"], trust=wrong_ca, size=0)
            check("/direct", ["tls", "0"], base=origin.replace("localhost", "127.0.0.1"), size=0)
            check("/direct", ["invalid_input", "0"], base=plain_origin)
            check("/direct", ["invalid_input", "0"], base=origin.replace("https://", "https://user@"))
            check("//other.example/", ["invalid_input", "0"])
            check("/large", ["limit", "0"], limit=1024, size=0)
            check("/large", ["none", "200"], limit=8192, size=8192)
            check("/slow", ["timeout", "0"], timeout=200, size=0)
            check("/slow", ["cancelled", "0"], cancel=150, size=0)
            check("/never", ["cancelled", "0"], cancel=0, size=0)
            with lock:
                observed = list(events)
            redirects = [event for event in observed if event[0].startswith("/redirect/")]
            assert len(redirects) == 30 and all(event[2] for event in redirects), redirects
            assert not any(event[0] in ("/sink", "/never") for event in observed), observed
            assert not any(event[3] for event in observed), observed
            print(f"PASS: {checks} host HTTPS checks; 30 source redirects, zero destination requests, no cookies")
        finally:
            for server in servers:
                server.shutdown()
                server.server_close()

if __name__ == "__main__":
    main(sys.argv[1])
