# SPDX-License-Identifier: GPL-3.0-only
import json
from pathlib import Path
import tempfile
import unittest
from run_cares_vega_probe import verify_dns_logs, verify_curl_dns_logs
from vega_dns_tcp_fixture import verify

EVENTS = [
    {"event":"stall","name":"stall.lab.invalid","transport":"tcp"},
    {"event":"closed","closed":True,"elapsed":1.0},
    {"event":"resolved","name":"immich.lab.invalid","transport":"tcp"},
]
MESSAGES = ["VERSION PASS","DNS STARTED","CANCEL ACCEPTED background",
            "DNS CANCELLED AND DESTROYED","ALL PASS"]
def logs(messages):
    return [f"test 'CARES_DNS_PROBE', '{message}'" for message in messages]

class DnsVerifierTest(unittest.TestCase):
    def check(self,events):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            p.write_text("READY\n"+"\n".join(map(json.dumps,events))+"\n")
            verify(p)
    def test_exact_sequence(self):
        self.check(EVENTS)
        verify_dns_logs(logs(MESSAGES))
    def test_incomplete_or_extra(self):
        for events in (EVENTS[:-1],EVENTS+[EVENTS[0]],list(reversed(EVENTS))):
            with self.subTest(events=events),self.assertRaises(ValueError):
                self.check(events)
    def test_timeout_and_wrong_name(self):
        for events in ([EVENTS[0],dict(EVENTS[1],closed=False),EVENTS[2]],
                       [EVENTS[0],dict(EVENTS[1],elapsed=5),EVENTS[2]],
                       [dict(EVENTS[0],name="wrong.invalid"),*EVENTS[1:]]):
            with self.assertRaises(ValueError):
                self.check(events)
    def test_integrated_curl_dns_results(self):
        def curl_logs(messages):
            return [f"test 'CURL_DNS_PROBE', '{message}'" for message in messages]
        good = ["STARTED","PASS 1 26ms","PASS 2 27ms","PASS 3 0ms","ALL PASS 3"]
        verify_curl_dns_logs(curl_logs(good))
        for bad in (good[:-1], list(reversed(good)), good+["FAIL timeout"],
                    [good[0],"PASS 1 5000ms",*good[2:]],
                    [good[0],"PASS 1 -1ms",*good[2:]],
                    [good[0],"PASS 2 26ms",*good[2:]]):
            with self.assertRaises(ValueError):
                verify_curl_dns_logs(curl_logs(bad))

    def test_log_order_and_failures(self):
        for messages in (MESSAGES[1:],list(reversed(MESSAGES)),MESSAGES+["FAIL"]):
            with self.assertRaises(ValueError):
                verify_dns_logs(logs(messages))

if __name__=="__main__":
    unittest.main()
