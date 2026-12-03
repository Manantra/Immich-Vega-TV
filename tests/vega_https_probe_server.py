#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Disposable fixed-port TLS endpoint for the separate Vega VVD probe."""
import argparse
import json
from pathlib import Path
import ssl
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = "immich-vega-synthetic-network-test"
PORT = 18783

def cert(key, pem):
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-days", "1", "-subj", "/CN=localhost", "-addext",
                    "subjectAltName=IP:127.0.0.1", "-keyout", str(key), "-out", str(pem)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
    def do_GET(self):
        path = self.path if self.path in ("/direct", "/redirect", "/sink", "/slow", "/large") else "unexpected"
        key_ok = self.headers.get("x-api-key") == KEY
        print(json.dumps({"case": path, "synthetic_key": key_ok,
                          "cookie_present": bool(self.headers.get("Cookie"))}), flush=True)
        status, body = (200, b"{}") if key_ok else (401, b"{}")
        if path == "/redirect":
            status = 302
        elif path == "/large":
            body = b"x" * 8192
        elif path == "/slow":
            time.sleep(3)
        elif path == "unexpected":
            status = 404
        try:
            self.send_response(status)
            if path == "/redirect":
                self.send_header("Location", f"https://127.0.0.1:{PORT}/sink")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ssl.SSLError):
            pass

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["prepare", "serve"])
    parser.add_argument("scratch", type=Path)
    args = parser.parse_args()
    key, ca = args.scratch / "server.key", args.scratch / "transport-probe-ca.pem"
    if args.mode == "prepare":
        args.scratch.mkdir(mode=0o700, parents=True, exist_ok=False)
        cert(key, ca)
        cert(args.scratch / "wrong.key", args.scratch / "transport-probe-wrong-ca.pem")
        return
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(ca, key)
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
        server.socket = context.wrap_socket(server.socket, server_side=True)
        print("READY", flush=True)
        server.serve_forever()

if __name__ == "__main__":
    main()
