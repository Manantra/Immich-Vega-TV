#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Loopback-only test: accept TCP, read TLS ClientHello, never complete TLS."""
import argparse
import json
from pathlib import Path
import socketserver
import threading

PORT = 18788
KEY = b"immich-synthetic-cancel-only"
LOCK = threading.Lock()
OBSERVE_START = False

class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(8)
        data = bytearray()
        ended = False
        reported = False
        try:
            while len(data) < 65536:
                part = self.request.recv(4096)
                if not part:
                    ended = True
                    break
                data.extend(part)
                if OBSERVE_START and not reported and len(data) >= 6:
                    reported = True
                    with LOCK:
                        print(json.dumps({"event": "start", "tls_handshake":
                            data[0] == 22 and data[1] == 3 and data[5] == 1}), flush=True)
        except ConnectionResetError:
            ended = True
        except TimeoutError:
            pass
        # No raw network bytes or credentials in logs.
        with LOCK:
            print(json.dumps({"tls_handshake": len(data) >= 6 and data[0] == 22
                              and data[1] == 3 and data[5] == 1,
                              "credential_present": KEY in data,
                              "closed": ended}), flush=True)

class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True

def verify(path):
    lines = path.read_text().splitlines()
    if not lines or lines[0] != "READY":
        raise ValueError("fixture not ready")
    events = [json.loads(line) for line in lines[1:]]
    if len(events) != 4 or not all(
        event["tls_handshake"] is True and event["closed"] is True
        and event["credential_present"] is False for event in events
    ):
        raise ValueError(f"unexpected fixture observations: {events}")
    print("PASS four terminated TLS handshakes; no synthetic credential received")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["serve", "verify"])
    parser.add_argument("log", type=Path, nargs="?")
    parser.add_argument("--observe-start", action="store_true")
    args = parser.parse_args()
    OBSERVE_START = args.observe_start
    if args.mode == "verify":
        verify(args.log)
    else:
        with Server(("127.0.0.1", PORT), Handler) as server:
            print("READY", flush=True)
            server.serve_forever()
