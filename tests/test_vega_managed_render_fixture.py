# SPDX-License-Identifier: GPL-3.0-only
import json
import hashlib
from pathlib import Path
import tempfile
import unittest
import struct
import zlib
from vega_managed_render_fixture import picture, event, ORDER, verify
from vega_managed_image_fixture import fingerprint
from run_managed_memory_controls import verify_messages, labels_for, profile_for, verify_requests, run

class RenderFixtureTest(unittest.TestCase):
    def test_equal_size_distinct_valid_pngs(self):
        images=[picture(i) for i in range(3)]
        self.assertEqual(len(set(map(len,images))),1)
        self.assertEqual(len({fingerprint(p)["hash"] for p in images}),3)
        for data in images:
            self.assertEqual(data[:8],b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II",data[16:24]),(1024,1024))
            pos=8; chunks=[]
            while pos<len(data):
                size,kind=struct.unpack(">I4s",data[pos:pos+8])
                value=data[pos+8:pos+8+size]
                self.assertEqual(zlib.crc32(kind+value)&0xffffffff,struct.unpack(">I",data[pos+8+size:pos+12+size])[0])
                if kind==b"IDAT":chunks.append(value)
                pos+=12+size
            pixels=zlib.decompress(b"".join(chunks))
            self.assertEqual(len(pixels),1024*3073)
            self.assertTrue(all(pixels[i]==0 for i in range(0,len(pixels),3073)))
        with self.assertRaises(ValueError):picture(3)

    def test_exact_sequence_and_recovery(self):
        recovery={"event":"recovery","synthetic_key":True,"cookie_present":False}
        events=[recovery,*[event(i) for i in ORDER[:3]],recovery,*[event(i) for i in ORDER[3:]]]
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            def write(items):p.write_text("READY\n"+"\n".join(map(json.dumps,items))+"\n")
            write(events);verify(p);verify_requests(p,"split-render");verify_requests(p,"file-render")
            with self.assertRaises(ValueError):verify_requests(p,"asset-render")
            p.write_text("READY\n");verify_requests(p,"asset-render")
            for bad in (events[:-1],events[:4]+events[5:],events[:1]+[events[2],events[1]]+events[3:],
                events[:-1]+[dict(events[-1],cookie_present=True)]):
                write(bad)
                with self.assertRaises(ValueError):verify(p)

    def test_extended_file_render_requires_twelve_exact_cycles(self):
        mode="file-render-long"
        labels=["baseline","display-1","display-2","display-3","resumed",*[f"display-{i}" for i in range(4,13)],"cleared","idle-late"]
        self.assertEqual(labels_for(mode),labels)
        verify_messages(["START "+mode,*labels,"ALL PASS"],mode)
        with self.assertRaises(ValueError):verify_messages(["START "+mode,*labels[:-1],"ALL PASS"],mode)
        self.assertFalse(profile_for(mode,"pss",False))
        with self.assertRaises(ValueError):profile_for(mode,None,False)
        recovery={"event":"recovery","synthetic_key":True,"cookie_present":False}
        order=ORDER*2
        events=[recovery,*[event(i) for i in order[:3]],recovery,*[event(i) for i in order[3:]]]
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            def write(items):p.write_text("READY\n"+"\n".join(map(json.dumps,items))+"\n")
            write(events);verify_requests(p,mode)
            with self.assertRaises(ValueError):verify_requests(p,"file-render")
            for bad in (events[:-1],events+[event(0)],events[:4]+events[5:]):
                write(bad)
                with self.assertRaises(ValueError):verify_requests(p,mode)

    def test_smaller_preview_control(self):
        images=[picture(i,720) for i in range(3)]
        self.assertEqual(len(set(map(len,images))),1)
        self.assertEqual(len({hashlib.sha256(p).hexdigest() for p in images}),3)
        self.assertLess(len(images[0]),len(picture(0)))
        self.assertEqual(hashlib.sha256(picture(0)).hexdigest(),"890a1a9ed5edcda97c6720d585b29a45e2aa293cf91da89e1515a93938866adf")
        for data in images:
            self.assertEqual(struct.unpack(">II",data[16:24]),(720,720))
            pos=8; chunks=[]
            while pos<len(data):
                size,kind=struct.unpack(">I4s",data[pos:pos+8])
                value=data[pos+8:pos+8+size]
                self.assertEqual(zlib.crc32(kind+value)&0xffffffff,struct.unpack(">I",data[pos+8+size:pos+12+size])[0])
                if kind==b"IDAT":chunks.append(value)
                pos+=12+size
            self.assertEqual(len(zlib.decompress(b"".join(chunks))),720*(3*720+1))
        with self.assertRaises(ValueError):picture(0,480)
        mode="file-render-720"
        self.assertEqual(labels_for(mode),labels_for("file-render-long"))
        verify_messages(["START "+mode,*labels_for(mode),"ALL PASS"],mode)
        self.assertFalse(profile_for(mode,"pss",False))
        with self.assertRaises(ValueError):profile_for(mode,None,False)
        recovery={"event":"recovery","synthetic_key":True,"cookie_present":False}
        order=ORDER*2
        events=[recovery,*[event(i,720) for i in order[:3]],recovery,*[event(i,720) for i in order[3:]]]
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            p.write_text("READY\n"+"\n".join(map(json.dumps,events))+"\n")
            verify_requests(p,mode)
            with self.assertRaises(ValueError):verify_requests(p,"file-render-long")
            events[1]=event(0)
            p.write_text("READY\n"+"\n".join(map(json.dumps,events))+"\n")
            with self.assertRaises(ValueError):verify_requests(p,mode)

    def test_adapter_control_requires_extra_metadata_and_exact_phase_order(self):
        mode="file-adapter-render"
        with self.assertRaisesRegex(ValueError,"requires approval"):run(Path("unused"),mode)
        self.assertEqual(labels_for(mode),labels_for("file-render"))
        self.assertFalse(profile_for(mode,"pss",False))
        for profile in (None,"heap"):
            with self.assertRaises(ValueError):profile_for(mode,profile,False)
        verify_messages(["START "+mode,*labels_for(mode),"ALL PASS"],mode)
        recovery={"event":"recovery","synthetic_key":True,"cookie_present":False}
        expected=[recovery,event(0),event(1),recovery,event(2),recovery,event(0),event(1),event(2)]
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            def write(events):p.write_text("READY\n"+"\n".join(map(json.dumps,events))+"\n")
            write(expected);verify_requests(p,mode)
            for bad in (expected[:3]+expected[4:],expected+[event(0)],expected[:3]+[event(2),recovery]+expected[5:]):
                write(bad)
                with self.assertRaises(ValueError):verify_requests(p,mode)

    def test_application_viewer_requires_approval_and_exact_fixture(self):
        mode="file-viewer-render"
        with self.assertRaisesRegex(ValueError,"requires approval"):run(Path("unused"),mode)
        self.assertEqual(labels_for(mode),labels_for("file-render"))
        self.assertFalse(profile_for(mode,"pss",False))
        for profile in (None,"heap"):
            with self.assertRaises(ValueError):profile_for(mode,profile,False)
        verify_messages(["START "+mode,*labels_for(mode),"ALL PASS"],mode)
        recovery={"event":"recovery","synthetic_key":True,"cookie_present":False}
        expected=[recovery,*[event(i) for i in ORDER[:3]],recovery,*[event(i) for i in ORDER[3:]]]
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.log"
            def write(events):p.write_text("READY\n"+"\n".join(map(json.dumps,events))+"\n")
            write(expected);verify_requests(p,mode)
            for bad in (expected[:-1],expected[:3]+[recovery]+expected[3:],expected+[event(0)]):
                write(bad)
                with self.assertRaises(ValueError):verify_requests(p,mode)

    def test_exact_profile_and_phases(self):
        for mode in ("split-render","asset-render","file-render"):
            self.assertEqual(labels_for(mode),["baseline","display-1","display-2","display-3","resumed","display-4","display-5","display-6","cleared","idle-late"])
            labels=["START "+mode,*labels_for(mode),"ALL PASS"]
            verify_messages(labels,mode)
            with self.assertRaises(ValueError):verify_messages(labels[:5]+labels[6:],mode)
            self.assertFalse(profile_for(mode,"pss",False))
            self.assertTrue(profile_for(mode,"heap",False))
            with self.assertRaises(ValueError):profile_for(mode,None,False)

if __name__=="__main__":unittest.main()
