# SPDX-License-Identifier: GPL-3.0-only
import importlib.util
import pathlib
import unittest

script = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "summarize-crash.py"
spec = importlib.util.spec_from_file_location("crash_summary", script)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class CrashSummaryTest(unittest.TestCase):
    def test_primary_not_crowded_out_by_library_references(self):
        report = b"\0".join([f"libreact module {i}".encode() for i in range(100)] +
                             [b"RuntimeException: KeplerScript", b"TypeError: fixture failed"])
        primary, secondary = module.hints(report)
        self.assertIn("TypeError: fixture failed", primary)
        self.assertEqual(len(secondary), 20)

    def test_deduplication_bounds_and_sensitive_lines(self):
        report = b"\0".join([b"ReferenceError: fixture", b"ReferenceError: fixture",
                             b"TypeError: Authorization: Bearer synthetic",
                             b"fatal error password=synthetic",
                             b"SyntaxError: " + b"a"*1000, b"unrelated log line"])
        primary, secondary = module.hints(report)
        self.assertEqual(len(primary), 2)
        self.assertEqual(len(primary[1]), 500)
        self.assertEqual(secondary, [])
        self.assertNotIn("synthetic", "\n".join(primary))

if __name__ == "__main__":
    unittest.main()
