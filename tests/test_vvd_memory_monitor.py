# SPDX-License-Identifier: GPL-3.0-only
import unittest
from vvd_memory_monitor import FIELDS, summarize

def sample(pid, memory):
    return {"pid": pid, **{name: memory for name in FIELDS}}

class SummaryTest(unittest.TestCase):
    def test_median_and_sample_count(self):
        result = summarize([sample(7, 100), sample(7, 400), sample(7, 200)])
        self.assertEqual(result, {"pid": 7, "samples": 3, **{name: 200 for name in FIELDS}})
    def test_too_few_samples_rejected(self):
        with self.assertRaises(ValueError):
            summarize([sample(7, 100)])
    def test_process_change_rejected(self):
        with self.assertRaises(ValueError):
            summarize([sample(7, 100), sample(8, 200), sample(7, 300)])

if __name__ == "__main__":
    unittest.main()
