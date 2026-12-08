# SPDX-License-Identifier: GPL-3.0-only
"""Strict reference-frame admission for the known synthetic ARM64 VVD workload."""
import hashlib
from pathlib import Path
import tempfile
import time

# Exact PNGs of previously visually checked synthetic screens; no private data.
# Intentionally reject any changed window geometry, focus or rendering.
REFERENCES = {
    "baseline": "ca6b769394fd169cdee897f774b515b967b270fa28c9d35effadc78f9bf9570a",
    "gallery-a": "4c64a17e396c3a0ce3e5a5b10f1dd2a2e34da6c8cca4522b22fba209d7c58ab6",
    "viewer-a": "b38030c918669b6c9ff863d400d4e7c4ef79b2004c8d832175b2c8fd56ff93b7",
    "closed-a": "dee8ea3550f7078263fc90aff180ff0e8568eff20923dc0d3df68026c7ae966d",
    "gallery-b": "7fcbf9f96c85898a8c40b26f6fc35dcf898eb4e98cdfaa5c558411362d1b9dcc",
    "viewer-b": "4f06d1bf5f79ee89eebb6f50de620a492332a70058b54030b8756466cf10517f",
    "closed-b": "4cbab3caaa0eaa5671a12827a91e75c94ec9b44459e98896adf198ecdbab04dc",
}
for label, parent in (("idle-a-15","closed-a"), ("idle-a-45","closed-a"),
                      ("gallery-b-return","gallery-b"), ("idle-b-15","closed-b"),
                      ("idle-b-45","closed-b")):
    REFERENCES[label] = REFERENCES[parent]

WINDOW_QUERY = """import CoreGraphics
import Foundation
let ws = CGWindowListCopyWindowInfo([.optionAll,.excludeDesktopElements], kCGNullWindowID) as? [[String:Any]] ?? []
let targets = ws.filter {
    guard ($0[kCGWindowOwnerName as String] as? String) == "vega-virtual-device",
          let bounds = $0[kCGWindowBounds as String] as? [String:Any],
          let width = bounds["Width"] as? NSNumber, let height = bounds["Height"] as? NSNumber else { return false }
    return width.doubleValue == 1160 && height.doubleValue == 568
}
guard targets.count == 1, let id=targets[0][kCGWindowNumber as String] else {exit(1)}
print(id)
"""

def frame_digest(path):
    path = Path(path)
    if not 33 <= path.stat().st_size <= 16 * 1024 * 1024:
        raise ValueError("Unexpected reference-frame size")
    raw = path.read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
        raise ValueError("Unexpected reference-frame format")
    return hashlib.sha256(raw).hexdigest()

class ReferenceDriver:
    def __init__(self, output, command, device, check, lifecycle, health):
        self.output = Path(output)
        self.output.mkdir(mode=0o700, exist_ok=False)
        self.command, self.device, self.check = command, device, check
        self.lifecycle, self.health = lifecycle, health
        self.window = self.window_id()

    def window_id(self):
        value = self.command("swift", "-e", WINDOW_QUERY)
        if not value.isascii() or not value.isdecimal() or int(value) <= 0:
            raise ValueError("Unexpected VVD window identity")
        return value

    def capture(self, label, suffix, timeout=15):
        expected = REFERENCES[label]
        dest = self.output / (label + "-" + suffix + ".png")
        if dest.exists():
            raise ValueError("Refusing existing frame evidence")
        until = time.monotonic() + timeout
        with tempfile.TemporaryDirectory(dir=self.output) as scratch:
            candidate = Path(scratch) / "frame.png"
            while time.monotonic() < until:
                self.health()
                self.check()
                if self.window_id() != self.window:
                    raise ValueError("VVD window changed")
                self.command("screencapture", "-x", "-l", self.window, str(candidate))
                self.check()
                if frame_digest(candidate) == expected:
                    candidate.rename(dest)
                    return
                time.sleep(.25)
        raise ValueError("Reference frame mismatch: " + label)

    def key(self, key):
        self.health()
        self.check()
        if key not in ("KEY_ENTER","KEY_UP","KEY_RIGHT"):
            raise ValueError("Unexpected diagnostic key")
        self.device("shell", "inputd-cli button_press " + key)
        time.sleep(.35)

    def advance(self, label):
        # Before any input require the exact previously measured frame.
        previous = {
            "gallery-a":"baseline", "viewer-a":"gallery-a",
            "closed-a":"viewer-a", "gallery-b":"idle-a-45",
            "viewer-b":"gallery-b", "gallery-b-return":"viewer-b",
            "closed-b":"gallery-b-return",
        }.get(label)
        if previous:
            self.capture(previous, "before-" + label)
        if label in ("gallery-a","viewer-a","gallery-b","viewer-b"):
            self.key("KEY_ENTER")
        elif label == "closed-a":
            self.lifecycle()
        elif label == "gallery-b-return":
            self.key("KEY_RIGHT")
            self.key("KEY_ENTER")
        elif label == "closed-b":
            self.key("KEY_UP")
            self.key("KEY_RIGHT")
            self.key("KEY_ENTER")
        elif label not in ("baseline","idle-a-15","idle-a-45","idle-b-15","idle-b-45"):
            raise ValueError("Unexpected reference phase")
        self.capture(label, "before")
