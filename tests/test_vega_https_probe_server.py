#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Ensure the independent server log gate fails closed."""
import json
from pathlib import Path
import tempfile
import unittest

from vega_https_probe_server import expected_requests, verify

class LogVerifierTests(unittest.TestCase):
    def setUp(self):
        self.events = [dict(case=case, port=port, method=method, synthetic_key=True,
                            cookie_present=False, body_ok=True)
                       for case, port, method in expected_requests()]

    def verify_events(self, events):
        with tempfile.TemporaryDirectory() as scratch:
            log = Path(scratch) / "server.log"
            log.write_text("READY\n" + "\n".join(json.dumps(event) for event in events))
            verify(log)

    def test_exact_matrix(self):
        self.assertEqual(len(self.events), 40)
        self.assertEqual(sum(event["case"].startswith("/redirect/") for event in self.events), 30)
        self.verify_events(self.events)

    def test_missing_extra_or_reordered_requests(self):
        sink = dict(self.events[0], case="/sink")
        for events in (self.events[:-1], self.events + [sink],
                       [self.events[1], self.events[0]] + self.events[2:]):
            with self.subTest(events=len(events)), self.assertRaises(ValueError):
                self.verify_events(events)

    def test_credentials_cookies_and_body(self):
        for field, value in (("synthetic_key", False), ("synthetic_key", "false"),
                             ("cookie_present", True), ("body_ok", False)):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.verify_events([dict(self.events[0], **{field: value})] + self.events[1:])

if __name__ == "__main__":
    unittest.main()
