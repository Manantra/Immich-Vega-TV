# SPDX-License-Identifier: GPL-3.0-only
import json
from pathlib import Path
import tempfile
import unittest
from run_managed_memory_controls import LABELS, labels_for, check_memory_guard, verify_messages, verify_requests
from vega_managed_image_fixture import FIRST, route, fixture_event

class MemoryControlsTest(unittest.TestCase):
    def test_exact_phases(self):
        for mode in ("transport","encoded","encoded-long","asset"):
            messages=["START "+mode,*labels_for(mode),"ALL PASS"]
            verify_messages(messages,mode)
            for invalid in (messages[:-1],messages+["ALL PASS"],["START other",*messages[1:]],messages[:2]+messages[3:]):
                with self.assertRaises(ValueError):verify_messages(invalid,mode)
    def test_fixture_controls(self):
        recovery={"event":"recovery","synthetic_key":True,"cookie_present":False}
        image=fixture_event(route(FIRST,"preview"))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"fixture.log"
            def write(events):path.write_text("READY\n"+"\n".join(map(json.dumps,events))+"\n" if events else "READY\n")
            write([recovery,image,image]);verify_requests(path,"transport");verify_requests(path,"encoded")
            with self.assertRaises(ValueError):verify_requests(path,"asset")
            with self.assertRaises(ValueError):verify_requests(path,"encoded-long")
            write([recovery]+[image]*6);verify_requests(path,"encoded-long")
            with self.assertRaises(ValueError):verify_requests(path,"encoded")
            write([]);verify_requests(path,"asset")
            with self.assertRaises(ValueError):verify_requests(path,"transport")
            for bad in ([recovery,image],[recovery,image,dict(image,cookie_present=True)],[image,image,recovery]):
                write(bad)
                with self.assertRaises(ValueError):verify_requests(path,"transport")

    def test_long_memory_guard(self):
        check_memory_guard(80000,230000)
        with self.assertRaises(RuntimeError):check_memory_guard(80000,230001)
        with self.assertRaises(RuntimeError):check_memory_guard(10000,30001)

if __name__=="__main__":unittest.main()
