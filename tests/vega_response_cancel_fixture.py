#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Fixed local HTTPS response; observe incomplete body and peer closure."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import ssl
import time

PORT = 18786
KEY = "immich-vega-synthetic-network-test"
TOTAL = 65536
PARTIAL = b"[" + b" " * 1023

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        valid = self.headers.get("x-api-key") == KEY and not self.headers.get("Cookie") and self.headers.get("Content-Length", "0") == "0"
        if not valid or self.path not in ("/api/albums", "/api/server/version"):
            print(json.dumps({"event": "unexpected"}), flush=True)
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Connection", "close")
        if self.path == "/api/server/version":
            body = b'{"major":2}'
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            self.wfile.flush()
            print(json.dumps({"event": "recovery", "synthetic_key": True, "cookie_present": False}), flush=True)
            return
        self.send_header("Content-Length", str(TOTAL))
        self.end_headers()
        self.wfile.write(PARTIAL)
        self.wfile.flush()
        print(json.dumps({"event": "start", "tls": True, "sent": len(PARTIAL), "declared": TOTAL,
                          "synthetic_key": True, "cookie_present": False}), flush=True)
        started = time.monotonic()
        self.connection.settimeout(8)
        closed = False
        try:
            closed = self.connection.recv(1) == b""
        except (ConnectionResetError, ssl.SSLEOFError):
            closed = True
        except TimeoutError:
            pass
        print(json.dumps({"event": "closed", "closed": closed, "elapsed": time.monotonic()-started}), flush=True)

def read_events(path):
    lines = path.read_text().splitlines()
    if not lines or lines[0] != "READY":
        raise ValueError("Missing fixture readiness")
    return [json.loads(line) for line in lines[1:]]

def verify_partial(start, close):
    if start != {
        "event": "start", "tls": True, "sent": 1024, "declared": TOTAL,
        "synthetic_key": True, "cookie_present": False,
    }:
        raise ValueError("Unexpected partial response")
    if close.get("event") != "closed" or close.get("closed") is not True or not 0 <= close["elapsed"] < 5:
        raise ValueError("Peer did not close within five-second observation bound")

def verify(path):
    events = read_events(path)
    if len(events) != 3 or events[2] != {"event": "recovery", "synthetic_key": True, "cookie_present": False}:
        raise ValueError("Unexpected response fixture sequence")
    verify_partial(events[0], events[1])
    print("PASS: incomplete TLS response closed within five-second observation bound; subsequent HTTPS response succeeded", flush=True)

def verify_termination(path, cycles=2):
    events = read_events(path)
    if len(events) != 2 * cycles:
        raise ValueError("Unexpected termination fixture event count")
    for i in range(cycles):
        verify_partial(events[2*i], events[2*i+1])
    print(f"PASS: {cycles} incomplete TLS responses closed after process termination", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("serve", "verify"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    if args.mode == "verify":
        verify(args.path)
    else:
        with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(args.path / "server.pem", args.path / "server.key")
            server.socket = ctx.wrap_socket(server.socket, server_side=True)
            print("READY", flush=True)
            server.serve_forever()
