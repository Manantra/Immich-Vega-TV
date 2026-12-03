# SPDX-License-Identifier: GPL-3.0-only
import json
from pathlib import Path
import tempfile
import unittest
from run_managed_memory_controls import LABELS, labels_for, check_memory_guard, verify_messages, verify_requests, profile_for, existing_monitor_pids
from vega_managed_image_fixture import FIRST, route, fixture_event

class MemoryControlsTest(unittest.TestCase):
    def test_exact_phases(self):
        for mode in ("transport","encoded","encoded-long","split","split-long","asset","bridge-raw","js-raw","bridge-parse","bridge-uri"):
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
            write([recovery,image,image]);verify_requests(path,"transport");verify_requests(path,"encoded");verify_requests(path,"split")
            with self.assertRaises(ValueError):verify_requests(path,"asset")
            for mode in ("bridge-raw","js-raw","bridge-parse","bridge-uri"):
                with self.assertRaises(ValueError):verify_requests(path,mode)
            with self.assertRaises(ValueError):verify_requests(path,"encoded-long")
            with self.assertRaises(ValueError):verify_requests(path,"split-long")
            write([recovery]+[image]*6);verify_requests(path,"encoded-long");verify_requests(path,"split-long")
            with self.assertRaises(ValueError):verify_requests(path,"encoded")
            with self.assertRaises(ValueError):verify_requests(path,"split")
            write([recovery]+[image]*5)
            with self.assertRaises(ValueError):verify_requests(path,"split-long")
            write([recovery]+[image]*7)
            with self.assertRaises(ValueError):verify_requests(path,"split-long")
            write([]);verify_requests(path,"asset")
            verify_requests(path,"bridge-raw");verify_requests(path,"js-raw");verify_requests(path,"bridge-parse");verify_requests(path,"bridge-uri")
            with self.assertRaises(ValueError):verify_requests(path,"transport")
            for bad in ([recovery,image],[recovery,image,dict(image,cookie_present=True)],[image,image,recovery]):
                write(bad)
                with self.assertRaises(ValueError):verify_requests(path,"transport")
                with self.assertRaises(ValueError):verify_requests(path,"split")

    def test_bridge_requires_explicit_profile(self):
        for mode in ("bridge-raw","js-raw","bridge-parse","bridge-uri","split","split-long"):
            self.assertFalse(profile_for(mode,"pss",False))
            self.assertTrue(profile_for(mode,"heap",False))
            for profile,legacy in ((None,False),(None,True),("heap",True)):
                with self.assertRaises(ValueError):profile_for(mode,profile,legacy)
        self.assertFalse(profile_for("encoded","pss",False))
        self.assertTrue(profile_for("encoded","heap",False))
        with self.assertRaises(ValueError):profile_for("encoded","heap",True)
        self.assertTrue(profile_for("encoded-long",None,True))
        self.assertFalse(profile_for("encoded-long",None,False))
        with self.assertRaises(ValueError):profile_for("asset",None,True)

    def test_monitor_preflight_scopes_actual_executable(self):
        component="com.manantra.immichvegatv.netprobe.main"
        lines=f"""  7 /sdk/bin/../perf memory-monitor --app-name {component} --output json
  8 /bin/zsh -c perf memory-monitor --app-name {component}
  9 /sdk/perf memory-monitor --app-name {component}.other
 10 perf memory-monitor --app-name {component}
 11 /sdk/perf other --app-name {component}"""
        self.assertEqual(existing_monitor_pids(lines,component),[7,10])

    def test_long_memory_guard(self):
        check_memory_guard(80000,230000)
        with self.assertRaises(RuntimeError):check_memory_guard(80000,230001)
        with self.assertRaises(RuntimeError):check_memory_guard(10000,30001)

if __name__=="__main__":unittest.main()
