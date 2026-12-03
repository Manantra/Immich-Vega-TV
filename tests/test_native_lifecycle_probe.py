# SPDX-License-Identifier: GPL-3.0-only
import json
from pathlib import Path
import tempfile
import unittest
from run_native_lifecycle_probe import verify_events, verify_fixture, verify_identity

MESSAGES = ["REQUEST STARTED", "CLOSED background", "CANCELLED AND DISPOSED", "ALL PASS"]
EVENTS = [
    {"event": "start", "tls_handshake": True},
    {"tls_handshake": True, "credential_present": False, "closed": True},
]

def logs(messages):
    return [f"test 'IMMICH_LIFECYCLE_PROBE', '{message}'" for message in messages]

class LifecycleVerifierTest(unittest.TestCase):
    def test_ordered_events_with_optional_ready(self):
        verify_events(logs(MESSAGES))
        verify_events(logs(["READY", *MESSAGES]))

    def test_out_of_order_or_missing_events_rejected(self):
        for messages in (MESSAGES[1:], list(reversed(MESSAGES)), MESSAGES[:-1],
                         MESSAGES + ["FAIL unexpected"], MESSAGES + ["ALL PASS"]):
            with self.subTest(messages=messages), self.assertRaises(ValueError):
                verify_events(logs(messages))

    def test_managed_destruction_log(self):
        good=["REQUEST STARTED","WORKER DESTROYED background 25ms","ALL PASS"]
        verify_events(logs(good),managed=True)
        for bad in (good[:-1], list(reversed(good)), good+["FAIL"],
                    [good[0],"WORKER DESTROYED background 1000ms",good[2]],
                    [good[0],"WORKER DESTROYED inactive 25ms",good[2]],
                    [good[0],"WORKER DESTROYED background -1ms",good[2]]):
            with self.subTest(messages=bad), self.assertRaises(ValueError):
                verify_events(logs(bad),managed=True)

    def test_managed_session_log(self):
        good=["REQUEST STARTED","SESSION CLOSED background 25ms","ALL PASS"]
        verify_events(logs(good),managed_session=True)
        for bad in (good[:-1], list(reversed(good)), good+["FAIL unexpected"],
                    [good[0],"WORKER DESTROYED background 25ms",good[2]],
                    [good[0],"SESSION CLOSED background 1000ms",good[2]],
                    [good[0],"SESSION CLOSED inactive 25ms",good[2]]):
            with self.subTest(messages=bad), self.assertRaises(ValueError):
                verify_events(logs(bad),managed_session=True)

    def test_diagnostic_identity_is_not_main(self):
        manifest = """
[package]
id = "com.manantra.immichvegatv.netprobe"
[[components.interactive]]
id = "com.manantra.immichvegatv.netprobe.main"
"""
        verify_identity(manifest, "com.manantra.immichvegatv.netprobe.main")
        with self.assertRaises(ValueError):
            verify_identity(manifest, "com.manantra.immichvegatv.main")
        with self.assertRaises(ValueError):
            verify_identity(manifest + '\n[[components.interactive]]\nid="other"\n',
                            "com.manantra.immichvegatv.netprobe.main")

    def test_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.log"
            path.write_text("READY\n" + "\n".join(map(json.dumps, EVENTS)) + "\n")
            verify_fixture(path)

    def test_bad_fixture_rejected(self):
        for events in (EVENTS[:1], EVENTS + EVENTS,
                       [EVENTS[0], dict(EVENTS[1], closed=False)],
                       [EVENTS[0], dict(EVENTS[1], credential_present=True)]):
            with self.subTest(events=events), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "fixture.log"
                path.write_text("READY\n" + "\n".join(map(json.dumps, events)) + "\n")
                with self.assertRaises(ValueError):
                    verify_fixture(path)

if __name__ == "__main__":
    unittest.main()
