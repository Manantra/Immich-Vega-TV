#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Controlled host-only UDP DNS fixture; no real DNS names or external traffic."""
from pathlib import Path
from queue import Queue, Empty
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

def parse_query(packet):
    if len(packet) < 17:
        raise ValueError("short DNS query")
    ident, flags, questions, answers, authority, _ = struct.unpack_from("!6H", packet)
    if flags & 0x8000 or questions != 1 or answers or authority:
        raise ValueError("unexpected DNS header")
    labels = []
    pos = 12
    while True:
        size = packet[pos]
        pos += 1
        if not size:
            break
        if size > 63 or pos + size > len(packet):
            raise ValueError("invalid DNS name")
        labels.append(packet[pos:pos+size].decode("ascii").lower())
        pos += size
    kind, cls = struct.unpack_from("!HH", packet, pos)
    if kind not in (1, 28) or cls != 1:
        raise ValueError("unexpected question type")
    return ident, ".".join(labels), kind, packet[12:pos+4]

def run(executable):
    with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        hosts = Path(tmp) / "hosts"
        hosts.write_text("127.0.0.1 host-only.lab.invalid\n")
        sock.bind(("127.0.0.1", 0))
        sock.settimeout(0.1)
        port = sock.getsockname()[1]
        queries = Queue()
        stop = threading.Event()
        def serve():
            while not stop.is_set():
                try:
                    packet, peer = sock.recvfrom(4096)
                except socket.timeout:
                    continue
                try:
                    ident, name, kind, question = parse_query(packet)
                    queries.put((name, kind))
                    if name == "stall.lab.invalid" and kind == 1:
                        continue
                    if name not in ("immich.lab.invalid", "missing.lab.invalid"):
                        raise ValueError("unexpected name: " + (name if name.endswith(".invalid") else "<non-fixture name>"))
                    success = name == "immich.lab.invalid"
                    header = struct.pack("!6H", ident, 0x8180 if success else 0x8183, 1, int(success), 0, 0)
                    address = (socket.inet_aton("127.0.0.1") if kind == 1
                               else socket.inet_pton(socket.AF_INET6, "::1"))
                    answer = struct.pack("!HHHIH", 0xC00C, kind, 1, 0, len(address)) + address if success else b""
                    sock.sendto(header + question + answer, peer)
                except Exception as error:
                    queries.put(error)
        thread = threading.Thread(target=serve)
        thread.start()
        try:
            for mode in ("direct", "ipv6", "dual", "search", "hosts", "missing", "cancel", "destroy"):
                with subprocess.Popen([executable, mode, str(port), str(hosts)],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, text=True) as process:
                    try:
                        if mode in ("cancel", "destroy"):
                            assert queries.get(timeout=3) == ("stall.lab.invalid", 1)
                            started = time.monotonic()
                            output, error = process.communicate("stop\n", timeout=3)
                            elapsed = time.monotonic() - started
                            assert elapsed < 2, elapsed
                            print(f"{mode}: process completion after {elapsed*1000:.1f} ms")
                        else:
                            output, error = process.communicate(timeout=6)
                            if mode != "hosts":
                                expected = "missing.lab.invalid" if mode == "missing" else "immich.lab.invalid"
                                if mode == "dual":
                                    assert {queries.get(timeout=2), queries.get(timeout=2)} == {(expected, 1), (expected, 28)}
                                else:
                                    assert queries.get(timeout=2) == (expected, 28 if mode == "ipv6" else 1)
                        assert process.returncode == 0, (mode, output, error)
                        print(output.strip())
                        try:
                            extra = queries.get(timeout=0.15)
                        except Empty:
                            pass
                        else:
                            raise AssertionError(("unexpected query", mode, extra))
                    finally:
                        if process.poll() is None:
                            process.kill()
                            process.communicate()
        finally:
            stop.set()
            thread.join()

if __name__ == "__main__":
    run(sys.argv[1])
