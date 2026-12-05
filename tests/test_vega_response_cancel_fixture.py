# SPDX-License-Identifier: GPL-3.0-only
import json
from pathlib import Path
import tempfile
import unittest
from run_native_lifecycle_probe import verify_events
from vega_response_cancel_fixture import verify, verify_termination

EVENTS = [
    {"event":"start","tls":True,"sent":1024,"declared":65536,
     "synthetic_key":True,"cookie_present":False},
    {"event":"closed","closed":True,"elapsed":1.5},
    {"event":"recovery","synthetic_key":True,"cookie_present":False},
]
MESSAGES = ["REQUEST STARTED", "CANCEL ACCEPTED background", "PARTIAL DISCARDED", "ALL PASS"]

class ResponseVerifierTest(unittest.TestCase):
    def check(self, events):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp)/"fixture.log"
            log.write_text("READY\n"+"\n".join(map(json.dumps,events))+"\n")
            verify(log)
    def test_partial_and_recovery(self):
        self.check(EVENTS)
    def test_reject_incomplete_or_timed_out(self):
        for events in (EVENTS[:-1], [EVENTS[0],dict(EVENTS[1],elapsed=5),EVENTS[2]],
                       [EVENTS[0],dict(EVENTS[1],closed=False),EVENTS[2]]):
            with self.subTest(events=events), self.assertRaises(ValueError):
                self.check(events)
    def test_reject_cookie_and_unexpected_bytes(self):
        for start in (dict(EVENTS[0],cookie_present=True),dict(EVENTS[0],sent=65536)):
            with self.assertRaises(ValueError):
                self.check([start,*EVENTS[1:]])
    def test_termination_requires_two_exact_pairs(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp)/"fixture.log"
            pairs = EVENTS[:2] * 2
            log.write_text("READY\n"+"\n".join(map(json.dumps,pairs))+"\n")
            verify_termination(log)
            for bad in (pairs[:-1], pairs + [EVENTS[2]],
                        [*pairs[:3],dict(pairs[3],elapsed=5)]):
                log.write_text("READY\n"+"\n".join(map(json.dumps,bad))+"\n")
                with self.assertRaises(ValueError):
                    verify_termination(log)
    def test_response_lifecycle_order(self):
        logs=lambda messages:[f"test 'IMMICH_LIFECYCLE_PROBE', '{m}'" for m in messages]
        verify_events(logs(MESSAGES),response=True)
        for messages in (MESSAGES[1:],list(reversed(MESSAGES)),MESSAGES+["FAIL"]):
            with self.assertRaises(ValueError):
                verify_events(logs(messages),response=True)

if __name__ == "__main__":
    unittest.main()
