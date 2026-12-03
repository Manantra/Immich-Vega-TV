# SPDX-License-Identifier: GPL-3.0-only
import hashlib,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from scoped_render_assets import assets,generate
from vega_scoped_fixture import image
from run_managed_memory_controls import ASSET_MODES,SCOPED_LONG,labels_for,profile_for,run,verify_messages,verify_requests

class ScopedAssetTests(unittest.TestCase):
    def test_exact_named_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);generate(p);rows=assets()
            self.assertEqual(len(rows),96)
            self.assertEqual(len(set(n for n,_,_ in rows)),96)
            self.assertEqual(len({hashlib.sha256((p/n).read_bytes()).digest() for n,_,_ in rows}),14)
            for name,i,q in rows:
                self.assertEqual((p/name).read_bytes(),image(i,q))
                self.assertEqual((p/"ScopedRenderAssets.ts").read_text().count("require('./"+name+"')"),1)
            with self.assertRaises(ValueError):generate(p)
    def test_modes_fail_closed(self):
        for mode in ASSET_MODES:
            self.assertEqual(labels_for(mode),labels_for(SCOPED_LONG))
            self.assertFalse(profile_for(mode,"pss",False))
            for profile in (None,"heap"):
                with self.assertRaises(ValueError):profile_for(mode,profile,False)
            with patch("run_managed_memory_controls.preflight") as preflight:
                with self.assertRaises(ValueError):run(Path("unused"),mode)
                with self.assertRaises(ValueError):run(Path("unused"),mode,True,allow_main_reinstall=True)
                preflight.assert_not_called()
            verify_messages(["START "+mode,*labels_for(mode),"ALL PASS"],mode)
            with self.assertRaises(ValueError):verify_messages(["START "+SCOPED_LONG,*labels_for(mode),"ALL PASS"],mode)
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp)/"fixture.log";p.write_text("READY\n");verify_requests(p,mode)
                p.write_text('READY\n{"event":"unexpected"}\n')
                with self.assertRaises(ValueError):verify_requests(p,mode)
if __name__=="__main__":unittest.main()
