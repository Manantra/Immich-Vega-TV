#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Host-only test of managed worker with real, incomplete loopback HTTPS."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from queue import Queue
import ssl
import subprocess
import sys
import tempfile
import threading
import time

from test_native_https import cert

def observe_peer_end(connection):
    """Classify only terminal peer/socket conditions, not arbitrary I/O errors.

    OpenSSL can try to write a TLS record while reading. A broken pipe at
    that point means the connection is unusable, not necessarily a clean EOF.
    The independent client result and recovery assertions are still required.
    """
    try:
        return connection.recv(1) == b""
    except (ConnectionResetError, BrokenPipeError, ssl.SSLEOFError):
        return True
    except TimeoutError:
        return False

def run(executable, session=False):
    partial_path, recovery_path = ("/api/albums", "/api/server/version") if session else ("/partial", "/recovery")
    events = Queue()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if (self.headers.get("x-api-key") != "immich-vega-synthetic-network-test"
                    or self.headers.get("Cookie") is not None
                    or self.path not in (partial_path, recovery_path)):
                events.put(("unexpected",))
                self.send_error(400)
                return
            partial = self.path == partial_path
            body = b"[" + b" " * 1023 if partial else b"{}"
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", "65536" if partial else "2")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
            self.wfile.flush()
            if not partial:
                events.put(("recovery",))
                return
            started = time.monotonic()
            events.put(("partial", len(body)))
            self.connection.settimeout(6)
            closed = observe_peer_end(self.connection)
            events.put(("closed", closed, time.monotonic()-started))

    with tempfile.TemporaryDirectory() as tmp:
        key, ca = cert(Path(tmp), "worker", "IP:127.0.0.1")
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(ca, key)
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.socket = ctx.wrap_socket(server.socket, server_side=True)
            server_thread = threading.Thread(target=server.serve_forever)
            server_thread.start()
            try:
                origin = f"https://127.0.0.1:{server.server_port}"
                for mode in ("cancel", "shutdown"):
                    with subprocess.Popen([executable, mode, origin, str(ca)],
                                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.PIPE, text=True) as process:
                        try:
                            assert events.get(timeout=8) == ("partial", 1024)
                            output, error = process.communicate("stop\n", timeout=10)
                            assert process.returncode == 0, (output, error)
                            observed = [events.get(timeout=2) for _ in range(2 if mode == "cancel" else 1)]
                            # The fixture has separate handler threads; log order
                            # of peer EOF and recovery is not a synchronization guarantee.
                            assert sorted(event[0] for event in observed) == (
                                ["closed", "recovery"] if mode == "cancel" else ["closed"])
                            marker, closed, elapsed = next(event for event in observed if event[0] == "closed")
                            assert marker == "closed" and closed and 0 <= elapsed < 5
                            if mode == "cancel":
                                assert ("recovery",) in observed
                            assert events.empty()
                            print(output.strip())
                            print(f"PASS {mode}: independent peer closure after {elapsed:.3f}s")
                        finally:
                            if process.poll() is None:
                                process.kill()
                                process.communicate()
            finally:
                server.shutdown()
                server_thread.join()

if __name__ == "__main__":
    run(sys.argv[1], session=len(sys.argv)==3 and sys.argv[2]=="--session")
