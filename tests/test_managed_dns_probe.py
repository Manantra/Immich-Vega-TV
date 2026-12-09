# SPDX-License-Identifier: GPL-3.0-only
import unittest
from run_cares_vega_probe import verify_managed_dns_logs

GOOD = ["DNS QUERY PENDING", "DNS WORKER DESTROYED background 23ms", "ALL PASS"]

def logs(messages):
    return [f"test 'MANAGED_DNS_PROBE', '{message}'" for message in messages]

class ManagedDnsVerifierTest(unittest.TestCase):
    def test_exact_sequence(self):
        verify_managed_dns_logs(logs(GOOD))

    def test_reject_incomplete_or_wrong_state(self):
        for bad in (GOOD[:-1], GOOD[1:], list(reversed(GOOD)), GOOD+["ALL PASS"],
                    GOOD+["FAIL unexpected"],
                    [GOOD[0], "DNS WORKER DESTROYED inactive 23ms", GOOD[2]],
                    [GOOD[0], "DNS WORKER DESTROYED background 1000ms", GOOD[2]],
                    [GOOD[0], "DNS WORKER DESTROYED background -1ms", GOOD[2]]):
            with self.subTest(messages=bad), self.assertRaises(ValueError):
                verify_managed_dns_logs(logs(bad))

if __name__ == "__main__":
    unittest.main()
