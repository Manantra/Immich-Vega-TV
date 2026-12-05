#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""DNS-over-TCP fixture for a single simulated Vega test; never forwards queries."""
import argparse
import json
from pathlib import Path
import socket
import socketserver
import struct
import time
from test_cares_resolver_probe import parse_query

PORT = 18790

def read_exact(sock, count):
    data = b""
    while len(data) < count:
        part = sock.recv(count - len(data))
        if not part:
            raise EOFError("short DNS frame")
        data += part
    return data

class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(8)
        try:
            length, = struct.unpack("!H", read_exact(self.request, 2))
            if not 17 <= length <= 4096:
                raise ValueError("invalid length")
            ident, name, kind, question = parse_query(read_exact(self.request, length))
            if kind != 1 or name not in ("stall.lab.invalid", "immich.lab.invalid"):
                raise ValueError("non-fixture query")
            if name == "stall.lab.invalid":
                print(json.dumps({"event":"stall","name":name,"transport":"tcp"}), flush=True)
                start = time.monotonic()
                closed = False
                try:
                    closed = self.request.recv(1) == b""
                except ConnectionResetError:
                    closed = True
                except TimeoutError:
                    pass
                print(json.dumps({"event":"closed","closed":closed,"elapsed":time.monotonic()-start}), flush=True)
            else:
                reply = struct.pack("!6H",ident,0x8180,1,1,0,0) + question + struct.pack(
                    "!HHHIH4s",0xc00c,1,1,0,4,socket.inet_aton("127.0.0.1"))
                self.request.sendall(struct.pack("!H",len(reply))+reply)
                print(json.dumps({"event":"resolved","name":name,"transport":"tcp"}),flush=True)
        except (ValueError, EOFError, OSError):
            print(json.dumps({"event":"unexpected"}),flush=True)

class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True

def verify(path):
    lines = path.read_text().splitlines()
    if not lines or lines[0] != "READY":
        raise ValueError("No readiness marker")
    events = [json.loads(line) for line in lines[1:]]
    if len(events) != 3 or events[0] != {"event":"stall","name":"stall.lab.invalid","transport":"tcp"} or events[2] != {"event":"resolved","name":"immich.lab.invalid","transport":"tcp"}:
        raise ValueError("Unexpected DNS fixture sequence")
    close = events[1]
    if close.get("event") != "closed" or close.get("closed") is not True or not 0 <= close["elapsed"] < 5:
        raise ValueError("No timely peer closure")
    print(f"PASS: stalled TCP DNS connection closed after {close['elapsed']:.3f}s; recovery lookup succeeded",flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("serve","verify"))
    parser.add_argument("path",type=Path,nargs="?")
    args = parser.parse_args()
    if args.mode == "verify":
        verify(args.path)
    else:
        with Server(("127.0.0.1",PORT),Handler) as server:
            print("READY",flush=True)
            server.serve_forever()
