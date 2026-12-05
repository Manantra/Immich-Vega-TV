# SPDX-License-Identifier: GPL-3.0-only
import hashlib,json,struct,tempfile,unittest,zlib
from pathlib import Path
from unittest.mock import patch
from vega_scoped_fixture import IDS,thumbnail,image,route,expected,verify,expected_render,verify_render
from run_scoped_bridge_probe import MESSAGES,run,verify_messages

class ScopedFixtureTests(unittest.TestCase):
    def test_images(self):
        images=[thumbnail(i) for i in range(12)]
        self.assertEqual(len(set(IDS)),12)
        self.assertEqual(len({hashlib.sha256(data).hexdigest() for data in images}),12)
        self.assertEqual(len(set(images)),12)
        self.assertLessEqual(sum(map(len,images)),4*1024*1024)
        for data in images:
            self.assertLessEqual(len(data),512*1024)
            self.assertEqual(struct.unpack(">II",data[16:24]),(250,250))
            offset=8;raw=b""
            while offset<len(data):
                size=struct.unpack(">I",data[offset:offset+4])[0]
                kind=data[offset+4:offset+8];body=data[offset+8:offset+8+size]
                self.assertEqual(zlib.crc32(kind+body)&0xffffffff,struct.unpack(">I",data[offset+8+size:offset+12+size])[0])
                if kind==b"IDAT":raw+=body
                offset+=12+size
            self.assertEqual(len(zlib.decompress(raw)),250*(1+3*250))
        for i in range(2):
            self.assertEqual(struct.unpack(">II",image(i,"preview")[16:24]),(720,720))
        for i,q in [(-1,"thumbnail"),(12,"thumbnail"),(2,"preview"),(0,"original")]:
            with self.assertRaises(ValueError):route(i,q)
    def test_exact_events_and_markers(self):
        events=expected();self.assertEqual(len(events),17)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            def write(rows):p.write_text("READY\n"+"\n".join(map(json.dumps,rows))+"\n")
            write(events);verify(p);verify_messages(MESSAGES,p)
            for bad in (events[:-1],events+[events[-1]],events[:1]+events[2:3]+events[1:2]+events[3:]):
                write(bad)
                with self.assertRaises(ValueError):verify(p)
            write(events)
            with self.assertRaises(ValueError):verify_messages(MESSAGES[:-1],p)
    def test_render_sequence_and_guard(self):
        from run_managed_memory_controls import labels_for,profile_for,verify_messages,verify_requests,run,check_memory_guard,SCOPED_RENDER,SCOPED_LABELS
        mode=SCOPED_RENDER
        self.assertEqual(labels_for(mode),SCOPED_LABELS)
        self.assertFalse(profile_for(mode,"pss",False))
        for profile in (None,"heap"):
            with self.assertRaises(ValueError):profile_for(mode,profile,False)
        with self.assertRaisesRegex(ValueError,"requires approval"):run(Path("unused"),mode)
        verify_messages(["START "+mode,*SCOPED_LABELS,"ALL PASS"],mode)
        with self.assertRaises(ValueError):verify_messages(["START "+mode,*SCOPED_LABELS[:-1],"ALL PASS"],mode)
        events=expected_render();self.assertEqual(len(events),28)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            def write(rows):p.write_text("READY\n"+"\n".join(map(json.dumps,rows))+"\n")
            write(events);verify_render(p);verify_requests(p,mode)
            for bad in (events[:-1],events+[events[-1]],events[:1]+events[2:3]+events[1:2]+events[3:]):
                write(bad)
                with self.assertRaises(ValueError):verify_requests(p,mode)
        with self.assertRaises(RuntimeError):check_memory_guard(80000,230001)
    def test_long_render_sequence_and_approval(self):
        from run_managed_memory_controls import labels_for,profile_for,verify_messages,verify_requests,run,SCOPED_LONG
        mode=SCOPED_LONG
        labels=["baseline","gallery-1","viewer-1","viewer-2","gallery-2",
                "viewer-3","viewer-4","gallery-3","viewer-5","viewer-6","gallery-4",
                "viewer-7","viewer-8","gallery-5","viewer-9","viewer-10","gallery-6",
                "viewer-11","viewer-12","gallery-7","cleared","idle-late"]
        self.assertEqual(labels_for(mode),labels)
        self.assertFalse(profile_for(mode,"pss",False))
        for profile in (None,"heap"):
            with self.assertRaises(ValueError):profile_for(mode,profile,False)
        with patch("run_managed_memory_controls.preflight") as preflight:
            with self.assertRaisesRegex(ValueError,"requires approval"):run(Path("unused"),mode)
            with self.assertRaisesRegex(ValueError,"requires PSS"):run(Path("unused"),mode,True,allow_main_reinstall=True)
            preflight.assert_not_called()
        verify_messages(["START "+mode,*labels,"ALL PASS"],mode)
        with self.assertRaises(ValueError):verify_messages(["START "+mode,*labels[:4],*labels[5:],"ALL PASS"],mode)
        events=expected_render(rounds=6)
        self.assertEqual(len(events),98)
        self.assertEqual(sum(e["event"]=="image" and e["path"].endswith("size=thumbnail") for e in events),84)
        self.assertEqual(sum(e["event"]=="image" and e["path"].endswith("size=preview") for e in events),12)
        for rounds in (0,2,7,True):
            with self.assertRaises(ValueError):expected_render(rounds=rounds)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            def write(rows):p.write_text("READY\n"+"\n".join(map(json.dumps,rows))+"\n")
            write(events);verify_requests(p,mode)
            for bad in (expected_render(),events[:-1],events+[events[-1]],events[:14]+[events[15],events[14]]+events[16:]):
                write(bad)
                with self.assertRaises(ValueError):verify_requests(p,mode)
    def test_ownership_control_matches_long_render_and_requires_approval(self):
        from run_managed_memory_controls import labels_for,profile_for,verify_messages,verify_requests,run,SCOPED_LONG,SCOPED_OWNERSHIP
        mode=SCOPED_OWNERSHIP
        self.assertEqual(labels_for(mode),labels_for(SCOPED_LONG))
        self.assertFalse(profile_for(mode,"pss",False))
        for profile in (None,"heap"):
            with self.assertRaises(ValueError):profile_for(mode,profile,False)
        with patch("run_managed_memory_controls.preflight") as preflight:
            with self.assertRaisesRegex(ValueError,"requires approval"):run(Path("unused"),mode)
            with self.assertRaisesRegex(ValueError,"requires PSS"):run(Path("unused"),mode,True,allow_main_reinstall=True)
            preflight.assert_not_called()
        labels=labels_for(mode)
        verify_messages(["START "+mode,*labels,"ALL PASS"],mode)
        with self.assertRaises(ValueError):verify_messages(["START "+SCOPED_LONG,*labels,"ALL PASS"],mode)
        events=expected_render(rounds=6)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            for rows in (events,events[:-1],events+[events[-1]],events[:14]+[events[15],events[14]]+events[16:]):
                p.write_text("READY\n"+"\n".join(map(json.dumps,rows))+"\n")
                if rows==events:verify_requests(p,mode)
                else:
                    with self.assertRaises(ValueError):verify_requests(p,mode)
    def test_resize_control_matches_preview_workload_and_requires_approval(self):
        from run_managed_memory_controls import SCOPED_RESIZE,SCOPED_LONG,labels_for,profile_for,run,verify_requests,verify_messages
        from vega_scoped_fixture import expected_thumbnail_viewer
        mode=SCOPED_RESIZE
        self.assertEqual(labels_for(mode),labels_for(SCOPED_LONG))
        self.assertFalse(profile_for(mode,"pss",False))
        for profile in (None,"heap"):
            with self.assertRaises(ValueError):profile_for(mode,profile,False)
        with patch("run_managed_memory_controls.preflight") as preflight:
            with self.assertRaises(ValueError):run(Path("unused"),mode)
            with self.assertRaises(ValueError):run(Path("unused"),mode,True,allow_main_reinstall=True)
            preflight.assert_not_called()
        events=expected_render(rounds=6)
        self.assertEqual(len(events),98)
        verify_messages(["START "+mode,*labels_for(mode),"ALL PASS"],mode)
        with self.assertRaises(ValueError):verify_messages(["START "+SCOPED_LONG,*labels_for(mode),"ALL PASS"],mode)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            for rows in (events,expected_thumbnail_viewer(),events[:-1],events+[events[-1]],events[:14]+[events[15],events[14]]+events[16:]):
                p.write_text("READY\n"+"\n".join(map(json.dumps,rows))+"\n")
                if rows==events:verify_requests(p,mode)
                else:
                    with self.assertRaises(ValueError):verify_requests(p,mode)
    def test_thumbnail_viewer_control_exact_events_and_approval(self):
        from run_managed_memory_controls import SCOPED_THUMBNAIL,SCOPED_LONG,labels_for,profile_for,run,verify_requests,verify_messages
        from vega_scoped_fixture import expected_thumbnail_viewer
        mode=SCOPED_THUMBNAIL
        self.assertEqual(labels_for(mode),labels_for(SCOPED_LONG))
        self.assertFalse(profile_for(mode,"pss",False))
        for profile in (None,"heap"):
            with self.assertRaises(ValueError):profile_for(mode,profile,False)
        with patch("run_managed_memory_controls.preflight") as preflight:
            with self.assertRaises(ValueError):run(Path("unused"),mode)
            with self.assertRaises(ValueError):run(Path("unused"),mode,True,allow_main_reinstall=True)
            preflight.assert_not_called()
        events=expected_thumbnail_viewer()
        self.assertEqual(len(events),98)
        self.assertEqual(sum(e["event"]=="image" and e["path"].endswith("size=thumbnail") for e in events),96)
        verify_messages(["START "+mode,*labels_for(mode),"ALL PASS"],mode)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            for rows in (events,expected_render(rounds=6),events[:-1],events+[events[-1]],events[:14]+[events[15],events[14]]+events[16:]):
                p.write_text("READY\n"+"\n".join(map(json.dumps,rows))+"\n")
                if rows==events:verify_requests(p,mode)
                else:
                    with self.assertRaises(ValueError):verify_requests(p,mode)
    def test_focus_control_exact_events_and_approval(self):
        from run_managed_memory_controls import SCOPED_FOCUS,SCOPED_LONG,labels_for,profile_for,run,verify_requests,verify_messages
        from vega_scoped_fixture import expected_focus
        mode=SCOPED_FOCUS
        self.assertEqual(labels_for(mode),labels_for(SCOPED_LONG))
        self.assertFalse(profile_for(mode,"pss",False))
        for profile in (None,"heap"):
            with self.assertRaises(ValueError):profile_for(mode,profile,False)
        with patch("run_managed_memory_controls.preflight") as preflight:
            with self.assertRaises(ValueError):run(Path("unused"),mode)
            with self.assertRaises(ValueError):run(Path("unused"),mode,True,allow_main_reinstall=True)
            preflight.assert_not_called()
        events=expected_focus()
        self.assertEqual(len(events),42)
        self.assertEqual(sum(e["event"]=="image" and e["path"].endswith("size=thumbnail") for e in events),28)
        self.assertEqual(sum(e["event"]=="image" and e["path"].endswith("size=preview") for e in events),12)
        verify_messages(["START "+mode,*labels_for(mode),"ALL PASS"],mode)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            for rows in (events,events[:-1],events+[events[-1]],events[:1]+events[2:3]+events[1:2]+events[3:]):
                p.write_text("READY\n"+"\n".join(map(json.dumps,rows))+"\n")
                if rows==events:verify_requests(p,mode)
                else:
                    with self.assertRaises(ValueError):verify_requests(p,mode)
    def test_navigation_exact_sequence_and_same_pid_markers(self):
        from vega_scoped_fixture import expected_navigation,verify_navigation
        from run_scoped_bridge_probe import NAV_MARKERS,verify_navigation_result
        events=expected_navigation();self.assertEqual(len(events),28)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);ui=root/"ui.log";log=root/"device.log";fixture=root/"fixture.log"
            def write(rows):fixture.write_text("READY\n"+"\n".join(map(json.dumps,rows))+"\n")
            ui.write_text("SCOPED_NAVIGATION_PID 123\n"+"\n".join(NAV_MARKERS)+"\n")
            valid="com.manantra.immichvegatv.netprobe[123] 'IMMICH_SCOPED_NAV', 'START'\ncom.manantra.immichvegatv.netprobe[123] 'IMMICH_SCOPED_NAV', 'CLOSED'\n"
            log.write_text(valid);write(events)
            self.assertEqual(verify_navigation_result(ui,log,fixture),123)
            for bad in (events[:-1],events+[events[-1]],events[:12]+[events[13],events[12]]+events[14:]):
                write(bad)
                with self.assertRaises(ValueError):verify_navigation(fixture)
            write(events);log.write_text(valid.replace("[123] 'IMMICH_SCOPED_NAV', 'CLOSED'","[124] 'IMMICH_SCOPED_NAV', 'CLOSED'"))
            with self.assertRaises(ValueError):verify_navigation_result(ui,log,fixture)
            log.write_text(valid);ui.write_text("SCOPED_NAVIGATION_PID 123\n"+"\n".join(NAV_MARKERS[:-1]))
            with self.assertRaises(ValueError):verify_navigation_result(ui,log,fixture)
    def test_approval_before_preflight(self):
        with patch("run_scoped_bridge_probe.preflight") as preflight:
            with self.assertRaisesRegex(ValueError,"explicit approval"):run(Path("unused"))
            with self.assertRaisesRegex(ValueError,"explicit approval"):run(Path("unused"),navigation=True)
            preflight.assert_not_called()
if __name__=="__main__":unittest.main()
