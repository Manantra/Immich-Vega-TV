#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Loopback-only test server for a disposable Vega networking probe.
Never use a real API key. Output contains case names and booleans only.
"""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORTS = (18781, 18782)
KEY = "immich-vega-synthetic-network-test"
COOKIE = "immich_vega_probe=synthetic"
REDIRECT_CODES = (301, 302, 303, 307, 308)
CASE = re.compile(r"(same|cross)-(301|302|303|307|308)-(GET|POST)")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, payload=None, headers=()):
        body = json.dumps(payload or {}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.handle_probe()

    def do_POST(self):
        self.handle_probe()

    def handle_probe(self):
        self.connection.settimeout(3)
        length = self.headers.get("Content-Length", "0")
        if not length.isdecimal() or int(length) > 1024:
            self.reply(413)
            return
        if int(length):
            self.rfile.read(int(length))
        port = self.server.server_port
        # Do not log arbitrary paths, header values, bodies or peer addresses.
        has_key = self.headers.get("x-api-key") is not None
        synthetic_key = self.headers.get("x-api-key") == KEY
        probe_cookie = COOKIE in self.headers.get("Cookie", "").split("; ")
        if self.path == "/health":
            self.reply(200, {"probe": True})
            return
        if self.path == "/direct":
            self.reply(200 if synthetic_key else 401, {"key": synthetic_key})
            return
        if self.path == "/cookie/set":
            self.reply(200, {"probe": True}, (("Set-Cookie", COOKIE + "; Path=/cookie; Max-Age=120; HttpOnly"),))
            return
        if self.path == "/cookie/check":
            print(json.dumps({"case": "cookie-check", "probe_cookie": probe_cookie}), flush=True)
            self.reply(200, {"probe_cookie": probe_cookie})
            return
        if self.path == "/cookie/clear":
            self.reply(200, {}, (("Set-Cookie", "immich_vega_probe=; Path=/cookie; Max-Age=0"),))
            return
        match = CASE.fullmatch(self.path.removeprefix("/redirect/"))
        if self.path.startswith("/redirect/") and match and port == PORTS[0]:
            scope, code, method = match.groups()
            if self.command != method or not synthetic_key:
                self.reply(400)
                return
            destination = PORTS[0] if scope == "same" else PORTS[1]
            print(json.dumps({"case": match[0], "event": "source", "synthetic_key": True}), flush=True)
            self.reply(int(code), {}, (("Location", f"http://127.0.0.1:{destination}/sink/{match[0]}"),))
            return
        match = CASE.fullmatch(self.path.removeprefix("/sink/"))
        if self.path.startswith("/sink/") and match:
            print(json.dumps({"case": match[0], "event": "destination",
                              "method": self.command, "key_present": has_key,
                              "synthetic_key": synthetic_key}), flush=True)
            self.reply(200, {"destination": True})
            return
        self.reply(404)


def main():
    servers = []
    try:
        for port in PORTS:
            servers.append(ThreadingHTTPServer(("127.0.0.1", port), Handler))
        for server in servers:
            threading.Thread(target=server.serve_forever, daemon=True).start()
        print("READY: loopback HTTP diagnostic only", flush=True)
        threading.Event().wait(600)
    finally:
        for server in servers:
            server.server_close()


if __name__ == "__main__":
    main()
