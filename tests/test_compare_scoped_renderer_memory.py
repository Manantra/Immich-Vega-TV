# SPDX-License-Identifier: GPL-3.0-only
import json,tempfile,unittest
from pathlib import Path
from compare_scoped_renderer_memory import read_run,compare,ASSET_MODES
from run_managed_memory_controls import labels_for
from vvd_memory_monitor import FIELDS

class ComparisonTests(unittest.TestCase):
    def make(self,p,mode,pid,delta):
        (p/"memory").mkdir(parents=True)
        (p/"profile.json").write_text(json.dumps({"mode":mode,"profile":"pss"}))
        labels=labels_for(mode)
        phases=[{"pid":pid,"phase":label,"samples":3,
                 **{f:100+(delta if i else 0) for f in FIELDS}} for i,label in enumerate(labels)]
        (p/"memory/phases.json").write_text(json.dumps(phases))
        (p/"device.log").write_text("\n".join(f"com.manantra.immichvegatv.netprobe[{pid}] 'IMMICH_MEMORY_CONTROL', '{m}'"
                         for m in ["START "+mode,*labels,"ALL PASS"]))
        (p/"fixture.log").write_text("READY\n")
        return phases
    def test_matched_comparison(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a,b=p/"a",p/"b"
            self.make(a,ASSET_MODES[0],123,20);self.make(b,ASSET_MODES[1],456,50)
            x,y=read_run(a,ASSET_MODES[0]),read_run(b,ASSET_MODES[1])
            r=compare([x,y])
            self.assertEqual(x["phase_samples"],66)
            self.assertEqual(x["pss_growth_percent"],20)
            self.assertEqual(r["matched_pairs"][0]["idle_delta_difference"]["TOTAL_Pss"],30)
            self.assertEqual(len(r["matched_pairs"][0]["phase_delta_pss_difference"]),22)
            with self.assertRaises(ValueError):compare([x,x])
            with self.assertRaises(ValueError):compare([x,dict(y,pid=x["pid"])])
    def test_focus_comparison_discloses_different_workload(self):
        from run_managed_memory_controls import SCOPED_LONG,SCOPED_FOCUS
        from vega_scoped_fixture import expected_render,expected_focus
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a,b=p/"full",p/"focus"
            self.make(a,SCOPED_LONG,123,50);self.make(b,SCOPED_FOCUS,456,20)
            for root,events in ((a,expected_render(rounds=6)),(b,expected_focus())):
                (root/"fixture.log").write_text("READY\n"+"\n".join(map(json.dumps,events))+"\n")
            result=compare([read_run(a,SCOPED_LONG),read_run(b,SCOPED_FOCUS)])
            pair=result["matched_pairs"][0]
            self.assertIn("84 versus 28",pair["workload_note"])
            self.assertEqual(pair["idle_delta_difference"]["TOTAL_Pss"],30)
    def test_thumbnail_viewer_comparison_discloses_quality(self):
        from run_managed_memory_controls import SCOPED_LONG,SCOPED_THUMBNAIL
        from vega_scoped_fixture import expected_render,expected_thumbnail_viewer
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a,b=p/"full",p/"thumbnail"
            self.make(a,SCOPED_LONG,123,50);self.make(b,SCOPED_THUMBNAIL,456,20)
            for root,events in ((a,expected_render(rounds=6)),(b,expected_thumbnail_viewer())):
                (root/"fixture.log").write_text("READY\n"+"\n".join(map(json.dumps,events))+"\n")
            pair=compare([read_run(a,SCOPED_LONG),read_run(b,SCOPED_THUMBNAIL)])["matched_pairs"][0]
            self.assertIn("720-square preview versus 250-square thumbnail",pair["workload_note"])
            self.assertEqual(pair["idle_delta_difference"]["TOTAL_Pss"],30)
    def test_resize_comparison_preserves_image_workload(self):
        from run_managed_memory_controls import SCOPED_LONG,SCOPED_RESIZE
        from vega_scoped_fixture import expected_render
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a,b=p/"full",p/"resize"
            self.make(a,SCOPED_LONG,123,50);self.make(b,SCOPED_RESIZE,456,20)
            for root in (a,b):
                (root/"fixture.log").write_text("READY\n"+"\n".join(map(json.dumps,expected_render(rounds=6)))+"\n")
            pair=compare([read_run(a,SCOPED_LONG),read_run(b,SCOPED_RESIZE)])["matched_pairs"][0]
            self.assertIn("Same image bytes and counts",pair["workload_note"])
            self.assertEqual(pair["idle_delta_difference"]["TOTAL_Pss"],30)
    def test_invalid_runs(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"a";mode=ASSET_MODES[0]
            phases=self.make(p,mode,123,20)
            file=p/"memory/phases.json"
            for bad in (phases[:-1], [dict(phases[0],pid=0),*phases[1:]],
                        [dict(phases[0],samples=2),*phases[1:]],
                        [dict(phases[0],TOTAL_Pss=float("nan")),*phases[1:]],
                        [dict(phases[0],TOTAL_Pss=0),*phases[1:]]):
                file.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):read_run(p,mode)
            file.write_text(json.dumps(phases))
            (p/"device.log").write_text("")
            with self.assertRaises(ValueError):read_run(p,mode)

if __name__=="__main__":unittest.main()
