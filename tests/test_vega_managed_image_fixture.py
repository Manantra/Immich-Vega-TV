# SPDX-License-Identifier: GPL-3.0-only
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib
from vega_managed_image_fixture import png, fixture_event, route, FIRST, SECOND, verify, fingerprint

class ImageFixtureTest(unittest.TestCase):
    def test_png_dimensions_crc_and_sizes(self):
        for width,height in [(32,24),(1024,1024),(1536,1536)]:
            data=png(width,height)
            self.assertEqual(data[:8],b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II",data[16:24]),(width,height))
            position=8
            while position<len(data):
                count=struct.unpack(">I",data[position:position+4])[0]
                chunk=data[position+4:position+8+count]
                crc=struct.unpack(">I",data[position+8+count:position+12+count])[0]
                self.assertEqual(zlib.crc32(chunk)&0xffffffff,crc)
                if chunk[:4]==b"IDAT":
                    self.assertEqual(len(zlib.decompress(chunk[4:])),height*(width*3+1))
                position+=count+12
            self.assertEqual(position,len(data))
        self.assertLess(len(png(32,24)),2*1024*1024)
        self.assertLess(2*1024*1024,len(png(1024,1024)))
        self.assertLess(len(png(1024,1024)),6*1024*1024)
        self.assertGreater(len(png(1536,1536)),6*1024*1024)
        self.assertEqual(fingerprint(b""),{"length":0,"hash":2166136261})

    def test_exact_authenticated_request_order(self):
        recovery={"event":"recovery","synthetic_key":True,"cookie_present":False}
        events=[{"event":"start","tls":True,"sent":1024,"declared":65536,
                 "synthetic_key":True,"cookie_present":False},
                {"event":"closed","closed":True,"elapsed":1.0},recovery,
                fixture_event(route(FIRST,"thumbnail")),recovery,
                fixture_event(route(SECOND,"thumbnail")),fixture_event(route(FIRST,"preview")),
                fixture_event(route(SECOND,"preview")),fixture_event(route(SECOND,"thumbnail"))]
        with tempfile.TemporaryDirectory() as tmp:
            log=Path(tmp)/"fixture.log"
            def write(items):
                log.write_text("READY\n"+"\n".join(map(json.dumps,items))+"\n")
            write(events);verify(log)
            for bad in (events[:-1],events+events[-1:],events[:4]+[events[5],events[4]]+events[6:],
                        events[:3]+[dict(events[3],cookie_present=True)]+events[4:],
                        events[:7]+[dict(events[7],bytes=0)]+events[8:]):
                write(bad)
                with self.assertRaises(ValueError):verify(log)

if __name__=="__main__":unittest.main()
