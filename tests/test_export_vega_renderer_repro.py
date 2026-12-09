# SPDX-License-Identifier: GPL-3.0-only
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from export_vega_renderer_repro import export_bundle
from compare_scoped_renderer_memory import MODES, ASSET_MODES
from run_managed_memory_controls import (SCOPED_LONG, SCOPED_OWNERSHIP, SCOPED_FOCUS,
    SCOPED_THUMBNAIL, SCOPED_RESIZE, labels_for)
from vega_scoped_fixture import expected_render, expected_focus, expected_thumbnail_viewer
from vvd_memory_monitor import FIELDS

class SupportExportTests(unittest.TestCase):
    def make_runs(self, root):
        roots={}
        for i,mode in enumerate(MODES):
            p=root/mode
            roots[mode]=p
            (p/"memory").mkdir(parents=True)
            pid=100+i
            (p/"profile.json").write_text(json.dumps({"mode":mode,"profile":"pss"}))
            labels=labels_for(mode)
            phases=[{"pid":pid,"phase":label,"samples":3,
                     **{field:100+i*j for field in FIELDS},
                     "private_extra":"/Users/private-test-user/secret"} for j,label in enumerate(labels)]
            (p/"memory/phases.json").write_text(json.dumps(phases))
            (p/"device.log").write_text("\n".join(
                f"com.manantra.immichvegatv.netprobe[{pid}] 'IMMICH_MEMORY_CONTROL', '{m}'"
                for m in ["START "+mode,*labels,"ALL PASS"])+"\n/Users/private-test-user/secret\n")
            if mode in ASSET_MODES:events=[]
            elif mode==SCOPED_FOCUS:events=expected_focus()
            elif mode==SCOPED_THUMBNAIL:events=expected_thumbnail_viewer()
            elif mode in (SCOPED_LONG,SCOPED_OWNERSHIP,SCOPED_RESIZE):events=expected_render(rounds=6)
            else:raise AssertionError(mode)
            (p/"fixture.log").write_text("READY\n"+"".join(json.dumps(e)+"\n" for e in events))
            (p/"memory/samples.json").write_text("UNREVIEWED_RAW_LOG")
        return roots

    def test_allowlisted_export_and_checksums(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            roots=self.make_runs(p)
            out=p/"support.zip"
            report=export_bundle(out,roots)
            self.assertEqual(len(report["runs"]),7)
            self.assertEqual(len(report["matched_pairs"]),5)
            with zipfile.ZipFile(out) as z:
                self.assertEqual(set(z.namelist()),{"REPORT.md","NativeScopedAssetRenderProbe.tsx",
                    "generate_assets.py","phase-summary.json","LICENSE","SHA256SUMS"})
                for line in z.read("SHA256SUMS").decode().splitlines():
                    digest,name=line.split("  ")
                    self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(),digest)
                for name in z.namelist():
                    self.assertNotIn(b"/Users/private-test-user",z.read(name))
                    self.assertNotIn(b"UNREVIEWED_RAW_LOG",z.read(name))
                self.assertNotIn(b'"pid"',z.read("phase-summary.json"))
                self.assertNotIn(b"private_extra",z.read("phase-summary.json"))
            with self.assertRaises(ValueError):export_bundle(out,roots)

    def test_incomplete_or_unverified_input_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);roots=self.make_runs(p);out=p/"support.zip"
            with self.assertRaises(ValueError):export_bundle(out,{k:v for k,v in roots.items() if k!=SCOPED_LONG})
            (roots[SCOPED_LONG]/"device.log").write_text("")
            with self.assertRaises(ValueError):export_bundle(out,roots)
            self.assertFalse(out.exists())

if __name__=="__main__":unittest.main()
