# SPDX-License-Identifier: GPL-3.0-only
import unittest
import tempfile
from pathlib import Path
from run_offline_navigation_profile import (
    COMPONENT, PACKAGE, LABELS, FIELDS, AUDIT, visible_instance, parse_markers,
    audit_pair, summarize_run, guard, AuditStream, EXPECTED_MARKERS,
)

def phases():
    return [dict(phase=label, pid=7, samples=5, **{f: 10000 + 100*i for f in FIELDS})
            for i, label in enumerate(LABELS)]

def markers(account):
    return [f"AUDITED CLOSE {account} {AUDIT[account]}", f"CLOSED {account}"]

class ProfileTest(unittest.TestCase):
    def test_exact_instance(self):
        self.assertEqual(visible_instance(f"{COMPONENT} I 7 11 VISIBLE PERMANENT"), (7, 11))
        for value in (f"{COMPONENT} I 7 11 NOT_VISIBLE", "com.other.main I 7 11 VISIBLE",
                      f"{COMPONENT} I 0 11 VISIBLE", f"{COMPONENT} I 7 11 VISIBLE\n{COMPONENT} I 8 12 VISIBLE"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                visible_instance(value)

    def test_marker_pid_scope(self):
        log = "\n".join(f"{pkg}[{pid}]: 'IMMICH_OFFLINE_NAV', '{m}'"
                        for pkg, pid, m in [(PACKAGE, 7, markers("A")[0]), (PACKAGE, 9, "FAIL"),
                                             ("com.other", 7, "FAIL"), (PACKAGE, 7, markers("A")[1])])
        self.assertEqual(audit_pair(parse_markers(log, 7), "A"), markers("A"))

    def test_stream_cumulative_exact_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"markers.json"
            stream=AuditStream(7,out)
            def line(marker,pid=7):
                return f"{PACKAGE}[{pid}]: 'IMMICH_OFFLINE_NAV', '{marker}'"
            stream.accept(line("FAIL",9))
            self.assertEqual(stream.verify("baseline",0),[])
            for marker in EXPECTED_MARKERS[:3]:
                stream.accept(line(marker))
            self.assertEqual(stream.verify("closed-a",0),list(EXPECTED_MARKERS[:3]))
            with self.assertRaises(ValueError):
                stream.verify("closed-b",0)
            for marker in EXPECTED_MARKERS[3:]:
                stream.accept(line(marker))
            self.assertEqual(stream.verify("closed-b",0),list(EXPECTED_MARKERS))
            stream.accept(line("CLOSED B"))
            with self.assertRaises(ValueError):
                stream.snapshot()

    def test_stream_rejects_missing_open_and_failure(self):
        for marker in ("AUDITED CLOSE A 13","FAIL cleanup"):
            with tempfile.TemporaryDirectory() as tmp:
                stream=AuditStream(7,Path(tmp)/"markers.json")
                stream.accept(f"{PACKAGE}[7]: 'IMMICH_OFFLINE_NAV', '{marker}'")
                with self.assertRaises(ValueError):
                    stream.snapshot()

    def test_bad_audit(self):
        for value in ([], ["AUDITED CLOSE A 0", "CLOSED A"], markers("A")[::-1],
                      markers("A") + ["FAIL cleanup"], markers("A") * 2):
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit_pair(value, "A")

    def test_valid_summary(self):
        report = summarize_run(phases(), 7, markers("A"), markers("B"))
        self.assertEqual(report["phase_samples"], 60)
        self.assertEqual(report["audited_responses"], {"A": 13, "B": 25})
        self.assertEqual(report["metrics"]["TOTAL_Pss"]["idle_b_late_delta"], 1100)

    def test_bad_phases(self):
        for change in (lambda p: p.pop(), lambda p: p[1].update(pid=8),
                       lambda p: p[1].update(samples=2), lambda p: p[1].update(TOTAL_Pss=float("nan")),
                       lambda p: p[1].update(TOTAL_Pss=40000), lambda p: p[1].update(OTHER_Uss=-1)):
            data=phases();change(data)
            with self.assertRaises(ValueError):
                summarize_run(data, 7, markers("A"), markers("B"))

    def test_guard_delta_and_ratio(self):
        for baseline, measured in ((0, 0), (1000, 3001), (1000000, 1150001)):
            with self.assertRaises(ValueError):
                guard(baseline, measured)

if __name__ == "__main__":
    unittest.main()
