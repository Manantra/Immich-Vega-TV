#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Disposable fixed-port TLS endpoints for the separate Vega VVD probe."""
import argparse
import json
from pathlib import Path
import re
import ssl
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = "immich-vega-synthetic-network-test"
PORT = 18783
SECOND = 18784
PLAIN = 18785
SCOPES = ("same", "cross", "downgrade")
CODES = (301, 302, 303, 307, 308)
METHODS = ("GET", "POST")
REDIRECT = re.compile(r"/redirect/(same|cross|downgrade)/(301|302|303|307|308)/(GET|POST)")

def cert(key, pem, san):
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-days", "1", "-subj", "/CN=localhost", "-addext",
                    "subjectAltName=" + san, "-keyout", str(key), "-out", str(pem)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

class Server(ThreadingHTTPServer):
    def handle_error(self, request, address):
        if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError, ssl.SSLError)):
            super().handle_error(request, address)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
    def do_GET(self):
        self.handle_probe()
    def do_POST(self):
        self.handle_probe()
    def handle_probe(self):
        self.connection.settimeout(4)
        match = REDIRECT.fullmatch(self.path)
        path = self.path if match or self.path in (
            "/direct", "/sink", "/slow", "/large", "/cookie/set", "/cookie/check") else "unexpected"
        key_ok = self.headers.get("x-api-key") == KEY
        cookie = bool(self.headers.get("Cookie"))
        length = self.headers.get("Content-Length", "0")
        body_ok = length.isdecimal() and int(length) <= 1024
        if body_ok:
            posted = self.rfile.read(int(length))
            body_ok = posted == (b"{}" if self.command == "POST" else b"")
        print(json.dumps({"case": path, "port": self.server.server_port, "method": self.command,
                          "synthetic_key": key_ok, "cookie_present": cookie,
                          "body_ok": body_ok}), flush=True)
        status, body, headers = 200, b"{}", []
        if not key_ok or not body_ok or cookie:
            status = 400
        elif match:
            scope, code, method = match.groups()
            if self.server.server_port != PORT or method != self.command:
                status = 400
            else:
                status = int(code)
                target = {"same": f"https://127.0.0.1:{PORT}",
                          "cross": f"https://localhost:{SECOND}",
                          "downgrade": f"http://127.0.0.1:{PLAIN}"}[scope]
                headers.append(("Location", target + "/sink"))
        elif path == "/large":
            body = b"x" * 8192
        elif path == "/slow":
            time.sleep(3)
        elif path == "/cookie/set":
            headers.append(("Set-Cookie", "synthetic=yes; Path=/; Secure; HttpOnly"))
        elif path == "unexpected":
            status = 404
        try:
            self.send_response(status)
            for name, value in headers:
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ssl.SSLError):
            pass

def expected_requests():
    expected = [("/direct", PORT, "GET"), ("/direct", PORT, "POST"),
                ("/direct", SECOND, "GET")]
    expected += [(f"/redirect/{scope}/{code}/{method}", PORT, method)
                 for scope in SCOPES for code in CODES for method in METHODS]
    expected += [("/cookie/set", PORT, "GET"), ("/cookie/check", PORT, "GET"),
                 ("/large", PORT, "GET"), ("/large", PORT, "GET"),
                 ("/slow", PORT, "GET"), ("/slow", PORT, "GET"), ("/direct", PORT, "GET")]
    return expected

def verify(log):
    lines = log.read_text().splitlines()
    if not lines or lines[0] != "READY":
        raise ValueError("Missing server readiness")
    events = [json.loads(line) for line in lines[1:]]
    expected = expected_requests()
    actual = [(event["case"], event["port"], event["method"]) for event in events]
    if actual != expected:
        raise ValueError(f"Unexpected request sequence: {actual}")
    if not all(event["synthetic_key"] is True and event["cookie_present"] is False
               and event["body_ok"] is True for event in events):
        raise ValueError("Credential, cookie or request body check failed")
    print(f"PASS: {len(events)} expected HTTP requests, 30 redirects, zero sink requests, no cookies")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["prepare", "serve", "verify"])
    parser.add_argument("scratch", type=Path)
    args = parser.parse_args()
    if args.mode == "verify":
        verify(args.scratch)
        return
    key, ca = args.scratch / "server.key", args.scratch / "server.pem"
    key2, ca2 = args.scratch / "second.key", args.scratch / "second.pem"
    if args.mode == "prepare":
        args.scratch.mkdir(mode=0o700, parents=True, exist_ok=False)
        cert(key, ca, "IP:127.0.0.1")
        cert(key2, ca2, "DNS:localhost")
        cert(args.scratch / "wrong.key", args.scratch / "transport-probe-wrong-ca.pem", "IP:127.0.0.1")
        (args.scratch / "transport-probe-ca.pem").write_bytes(ca.read_bytes() + ca2.read_bytes())
        return
    servers = []
    try:
        for port, cert_key in ((PORT, (ca, key)), (SECOND, (ca2, key2)), (PLAIN, None)):
            server = Server(("127.0.0.1", port), Handler)
            servers.append(server)
            if cert_key:
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.load_cert_chain(*cert_key)
                server.socket = context.wrap_socket(server.socket, server_side=True)
        for server in servers:
            threading.Thread(target=server.serve_forever, daemon=True).start()
        print("READY", flush=True)
        threading.Event().wait(600)
    finally:
        for server in servers:
            server.server_close()

if __name__ == "__main__":
    main()
