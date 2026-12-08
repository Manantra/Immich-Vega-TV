# SPDX-License-Identifier: GPL-3.0-only
import unittest
import tempfile
import os
import time
from unittest.mock import patch
import hashlib
from pathlib import Path
from run_offline_navigation_profile import (
    COMPONENT, PACKAGE, LABELS, FIELDS, AUDIT, visible_instance, parse_markers,
    audit_pair, summarize_run, guard, AuditStream, EXPECTED_MARKERS, read_confirmation, confirm_phase,
)

from offline_navigation_reference import ReferenceDriver, REFERENCES, frame_digest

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

    def test_confirmation_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"baseline.ok"
            self.assertFalse(read_confirmation(p,"baseline"))
            p.write_text("baseline\n")
            p.chmod(0o600)
            self.assertTrue(read_confirmation(p,"baseline"))
            with self.assertRaises(ValueError):
                confirm_phase(Path(tmp),"baseline",timeout=0)
            p.write_text("badlabel\n")
            with self.assertRaises(ValueError):
                read_confirmation(p,"baseline")
            p.unlink()
            p.symlink_to("missing")
            with self.assertRaises(OSError):
                read_confirmation(p,"baseline")
            p.unlink()
            os.mkfifo(p,0o600)
            with self.assertRaises(ValueError):
                read_confirmation(p,"baseline")

    def test_confirmation_deadline(self):
        with tempfile.TemporaryDirectory() as tmp:
            before=time.monotonic()
            with self.assertRaises(ValueError):
                confirm_phase(Path(tmp),"baseline",timeout=.01)
            self.assertLess(time.monotonic()-before,1)

    def test_reference_frame_exact_and_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            data=b"\x89PNG\r\n\x1a\n"+b"\0"*4+b"IHDR"+b"x"*25
            digest=hashlib.sha256(data).hexdigest()
            calls=[]
            def command(*a):
                if a[0]=="swift": return "123"
                if a[0]=="screencapture":
                    Path(a[-1]).write_bytes(data)
                    return ""
                raise AssertionError(a)
            driver=ReferenceDriver(root/"frames", command,
                lambda *a: calls.append(a), lambda:None, lambda:None, lambda:None)
            with patch.dict(REFERENCES,{"baseline":digest}):
                driver.capture("baseline","before")
                self.assertEqual(frame_digest(root/"frames/baseline-before.png"),digest)
                with self.assertRaises(ValueError):
                    driver.capture("baseline","before")
            with patch.dict(REFERENCES,{"baseline":"0"*64}):
                with self.assertRaises(ValueError):
                    driver.capture("baseline","bad",timeout=.01)
            self.assertFalse(calls)

    def test_reference_transitions_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            calls=[]
            driver=ReferenceDriver(Path(tmp)/"frames",lambda *a:"123",
                lambda *a:calls.append(a[-1]),lambda:None,
                lambda:calls.append("background/foreground"),lambda:None)
            with patch.object(driver,"capture",side_effect=ValueError("mismatch")):
                with self.assertRaises(ValueError):
                    driver.advance("gallery-a")
                self.assertFalse(calls)
            with patch.object(driver,"capture") as capture, patch("offline_navigation_reference.time.sleep"):
                for label in LABELS:
                    driver.advance(label)
                self.assertEqual(calls,["inputd-cli button_press KEY_ENTER",
                    "inputd-cli button_press KEY_ENTER","background/foreground",
                    "inputd-cli button_press KEY_ENTER","inputd-cli button_press KEY_ENTER",
                    "inputd-cli button_press KEY_RIGHT","inputd-cli button_press KEY_ENTER",
                    "inputd-cli button_press KEY_UP","inputd-cli button_press KEY_RIGHT",
                    "inputd-cli button_press KEY_ENTER"])
                self.assertEqual(capture.call_count,19)
                self.assertEqual(set(REFERENCES),set(LABELS))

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
