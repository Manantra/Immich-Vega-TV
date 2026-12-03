# SPDX-License-Identifier: GPL-3.0-only
import unittest
from compare_video_memory import comparison
from vvd_memory_monitor import FIELDS

def phases(mode):
    names = ["baseline"]
    for i in range(1, 13):
        if mode != "navigation" and i in (1, 6, 12):
            names.append(f"{'playing' if mode == 'play' else 'paused'}-{i}")
        names.append(f"closed-{i}")
    names.append("final-idle")
    return [dict(phase=name, pid=7, samples=4, **{k: 100+i for k in FIELDS})
            for i, name in enumerate(names)]

class ComparisonTest(unittest.TestCase):
    def test_all_modes(self):
        for mode in ("navigation", "paused", "play"):
            result = comparison(phases(mode), mode)
            self.assertEqual(len(result["closed_pss"]), 12)
            self.assertEqual(result["metrics"]["TOTAL_Pss"]["baseline"], 100)
            self.assertGreater(result["metrics"]["TOTAL_Pss"]["delta_first_close"], 0)

    def test_missing_phase(self):
        with self.assertRaises(ValueError):
            comparison(phases("play")[:-1], "play")

    def test_wrong_mode(self):
        with self.assertRaises(ValueError):
            comparison(phases("paused"), "play")

    def test_process_change(self):
        data = phases("play")
        data[-1]["pid"] += 1
        with self.assertRaises(ValueError):
            comparison(data, "play")

    def test_invalid_sample(self):
        data = phases("navigation")
        data[-1]["TOTAL_Pss"] = float("nan")
        with self.assertRaises(ValueError):
            comparison(data, "navigation")

if __name__ == "__main__":
    unittest.main()
