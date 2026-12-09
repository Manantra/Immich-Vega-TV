# SPDX-License-Identifier: GPL-3.0-only
import unittest
from vvd_memory_monitor import FIELDS, HEAP_FIELDS, MemoryMonitor, summarize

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

    def test_heap_summary_does_not_invent_pid(self):
        rows = [dict(pid=None, **{name: value for name in HEAP_FIELDS})
                for value in (100, 200, 300)]
        result = summarize(rows, HEAP_FIELDS)
        self.assertIsNone(result["pid"])
        self.assertEqual(result["allocated_bytes"], 200)
        self.assertEqual(result["samples"], 3)

    def test_invalid_values_rejected(self):
        for value in (float("nan"), float("inf"), -1, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                summarize([sample(7, 100), sample(7, value), sample(7, 200)])

    def test_only_known_offline_components_can_be_profiled(self):
        for component in ("com.manantra.immichvegatv.main",
                          "com.manantra.immichvegatv.mediaprobe.main",
                          "com.manantra.immichvegatv.netprobe.main",
                          "com.manantra.immichofflinenavprofile.main",
                          "com.manantra.immichofflinenavprofile2.main", "com.manantra.immichofflinenavprofile3.main", "com.manantra.immichofflinenavprofile4.main"):
            monitor = MemoryMonitor("unused", component=component)
            self.assertEqual(monitor.component, component)
        with self.assertRaises(ValueError):
            MemoryMonitor("unused", component="com.example.unrelated")

if __name__ == "__main__":
    unittest.main()
