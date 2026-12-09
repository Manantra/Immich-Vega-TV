# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import struct
import tempfile
import unittest
import zlib
from compare_video_frames import compare,dimensions

def png(path,width=8,height=8,inside=100,outside=20):
    def chunk(name,data):
        return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data))
    raw=b"".join(b"\0"+b"".join(bytes((inside if 2<=x<6 and 2<=y<6 else outside,40,60))
        for x in range(width)) for y in range(height))
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,8,2,0,0,0))+
        chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b""))
    return path

class FrameEvidenceTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.a=png(self.root/"a.png")
        self.b=png(self.root/"b.png",outside=210)
        self.c=png(self.root/"c.png",inside=101)
    def test_exact_rgb_change_inside_not_outside(self):
        r=compare([self.a,self.b,self.c],(2,2,4,4))
        self.assertEqual(r["geometry"],[8,8])
        self.assertEqual([x["matches_first_crop"] for x in r["frames"]],[True,True,False])
        self.assertNotEqual(r["frames"][0]["png_sha256"],r["frames"][1]["png_sha256"])
    def test_wrong_geometry_and_invalid_crop_rejected(self):
        other=png(self.root/"other.png",width=9)
        for crop in ((-1,0,2,2),(0,0,0,4),(5,5,4,4)):
            with self.assertRaises(ValueError):compare([self.a,self.b],crop)
        with self.assertRaises(ValueError):compare([self.a,other],(2,2,4,4))
    def test_invalid_input_rejected(self):
        wrong=self.root/"wrong.png";wrong.write_bytes(b"x"*50)
        link=self.root/"link.png";link.symlink_to(self.a)
        for p in (wrong,link):
            with self.assertRaises(ValueError):dimensions(p)
        with self.assertRaises(ValueError):compare([self.a,self.a],(2,2,4,4))
if __name__=="__main__":unittest.main()
