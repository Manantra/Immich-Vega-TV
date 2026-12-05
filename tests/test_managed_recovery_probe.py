# SPDX-License-Identifier: GPL-3.0-only
import json
from pathlib import Path
import tempfile
import unittest
from run_managed_recovery_probe import verify_messages,verify_requests,verify_fixture_only,FIXTURE_PASS
from vega_managed_render_fixture import event

class RecoveryVerifierTest(unittest.TestCase):
    def test_strict_process_sequence(self):
        first=["RECOVERED 0","HELD 2"]
        for n in range(3):self.assertEqual(verify_messages(first,[f"RECOVERED {n}","HELD 2","CLEAN PASS"]),n)
        for second in (["RECOVERED 3","HELD 2","CLEAN PASS"],["RECOVERED 2","HELD 2"],["HELD 2","RECOVERED 2","CLEAN PASS"]):
            with self.assertRaises(ValueError):verify_messages(first,second)
        with self.assertRaises(ValueError):verify_messages(["RECOVERED 1","HELD 2"],["RECOVERED 2","HELD 2","CLEAN PASS"])

    def test_offline_fixture_requires_exact_positive_result_and_zero_requests(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture.log"
            p.write_text("READY\n")
            verify_fixture_only(["FIXTURE START",FIXTURE_PASS],p)
            for bad in (["FIXTURE START"],["FIXTURE START","PASS recovered 0"],["FIXTURE START",FIXTURE_PASS,FIXTURE_PASS]):
                with self.assertRaises(ValueError):verify_fixture_only(bad,p)
            p.write_text("READY\n"+json.dumps(event(0))+"\n")
            with self.assertRaises(ValueError):verify_fixture_only(["FIXTURE START",FIXTURE_PASS],p)

    def test_exact_independent_requests(self):
        expected=[event(0),event(1),event(0),event(1)]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture.log"
            def write(events):p.write_text("READY\n"+"\n".join(map(json.dumps,events))+"\n")
            write(expected);verify_requests(p)
            for bad in (expected[:-1],expected+[event(0)],expected[:-1]+[dict(event(1),cookie_present=True)]):
                write(bad)
                with self.assertRaises(ValueError):verify_requests(p)

if __name__=="__main__":unittest.main()
