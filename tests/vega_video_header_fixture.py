#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Loopback-only synthetic media fixture; never a production proxy.
Certificates are supplied by the test operator. No trust-store modifications.
"""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import ssl
import threading

PORTS = (18786, 18787, 18788)
KEYS = {"a": "synthetic-vega-video-a-not-a-secret", "b": "synthetic-vega-video-b-not-a-secret"}
ROUTES = {"/a.mp4", "/b.mp4", "/same", "/cross", "/downgrade", "/sink"}
MAX_VIDEO = 2 * 1024 * 1024


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        self.serve_media(False)

    def do_HEAD(self):
        self.serve_media(True)

    def serve_media(self, head):
        self.connection.settimeout(4)
        route = self.path if self.path in ROUTES else "unexpected"
        origin = self.server.origin
        keys = self.headers.get_all("x-api-key", [])
        key_class = next((name for name, value in KEYS.items() if keys == [value]),
                         "missing" if not keys else "other")
        ranges = self.headers.get_all("Range", [])
        range_class = "none" if not ranges else "invalid"
        span = None
        size = len(self.server.media)
        if len(ranges) == 1:
            match = re.fullmatch(r"bytes=(\d{1,9})-(\d{0,9})", ranges[0])
            suffix = re.fullmatch(r"bytes=-(\d{1,9})", ranges[0])
            if match:
                start = int(match[1]); end = min(int(match[2]) if match[2] else size-1, size-1)
                if start <= end:
                    span = start, end
                    range_class = "bounded" if match[2] else "open"
            elif suffix and int(suffix[1]) > 0:
                span = max(0, size-int(suffix[1])), size-1
                range_class = "suffix"
        cookie = bool(self.headers.get_all("Cookie", []))
        auth = bool(self.headers.get_all("Authorization", []))
        # Never log raw URLs, headers, byte positions, IPs, or media bytes.
        event = {"origin": origin, "route": route, "method": "HEAD" if head else "GET",
                 "key_class": key_class, "range_class": range_class,
                 "cookie_present": cookie, "authorization_present": auth}
        status, body, extra = 403, b"", {}
        if origin == "primary" and route in ("/same", "/cross", "/downgrade") and key_class == "a" and not cookie and not auth:
            status = 302
            extra["Location"] = {"/same": f"https://127.0.0.1:{PORTS[0]}/sink",
                                 "/cross": f"https://127.0.0.1:{PORTS[1]}/sink",
                                 "/downgrade": f"http://127.0.0.1:{PORTS[2]}/sink"}[route]
        elif origin == "primary" and route in ("/a.mp4", "/b.mp4") and key_class == route[1] and not cookie and not auth:
            extra = {"Content-Type": "video/mp4", "Accept-Ranges": "bytes", "Cache-Control": "no-store"}
            if not ranges:
                status, body = 200, self.server.media
            elif span is None:
                status, extra["Content-Range"] = 416, f"bytes */{size}"
            else:
                start, end = span
                status, body = 206, self.server.media[start:end+1]
                extra["Content-Range"] = f"bytes {start}-{end}/{size}"
        event["status"] = status
        with self.server.event_lock:
            self.server.record(event)
        self.send_response(status)
        for name, value in extra.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError, ssl.SSLError):
                pass


def make_server(port, origin, media, record, cert=None, key=None):
    if not 0 < len(media) <= MAX_VIDEO:
        raise ValueError("Invalid fixture size")
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.origin, server.media, server.record = origin, media, record
    server.event_lock = threading.Lock()
    try:
        if cert is not None:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(cert, key)
            server.socket = context.wrap_socket(server.socket, server_side=True)
        return server
    except BaseException:
        server.server_close()
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--cert", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--second-cert", type=Path, required=True)
    parser.add_argument("--second-key", type=Path, required=True)
    args = parser.parse_args()
    with args.fixture.open("rb") as f:
        media = f.read(MAX_VIDEO + 1)
    if len(media) > MAX_VIDEO or media[4:8] != b"ftyp":
        parser.error("Expected bounded synthetic MP4")
    lock = threading.Lock()
    def record(event):
        with lock:
            print(json.dumps(event), flush=True)
    servers = []
    try:
        for port, origin, cert, key in zip(PORTS, ("primary", "secondary", "plain"),
              (args.cert, args.second_cert, None), (args.key, args.second_key, None)):
            servers.append(make_server(port, origin, media, record, cert, key))
        for server in servers:
            threading.Thread(target=server.serve_forever, daemon=True).start()
        print("READY", flush=True)
        threading.Event().wait(300)
    finally:
        for server in servers:
            server.server_close()


if __name__ == "__main__":
    main()
