# SPDX-License-Identifier: GPL-3.0-only
import json
from pathlib import Path
import tempfile
import unittest
from vega_managed_formats_fixture import (FORMATS, load, format_event, verify, verify_memory_labels)
from vega_managed_image_fixture import FIRST, SECOND, route, fixture_event

class FormatFixtureTest(unittest.TestCase):
    def test_memory_labels(self):
        labels=["baseline","png","jpeg","webp","cleared"]
        verify_memory_labels(labels)
        for bad in (labels[:-1], list(reversed(labels)), labels+["cleared"], ["baseline","png","jpeg-failed","webp","cleared"]):
            with self.assertRaises(ValueError):verify_memory_labels(bad)

    def test_format_signatures_and_request_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            (directory/"fixture.jpg").write_bytes(b"\xff\xd8synthetic\xff\xd9")
            (directory/"fixture.webp").write_bytes(b"RIFF\x04\x00\x00\x00WEBP")
            data=load(directory)
            self.assertEqual(list(data),list(FORMATS))
            recovery={"event":"recovery","synthetic_key":True,"cookie_present":False}
            events=[{"event":"start","tls":True,"sent":1024,"declared":65536,
                     "synthetic_key":True,"cookie_present":False},
                    {"event":"closed","closed":True,"elapsed":1.0},recovery,
                    fixture_event(route(FIRST,"thumbnail")),recovery,
                    fixture_event(route(SECOND,"thumbnail")),fixture_event(route(FIRST,"preview")),
                    fixture_event(route(SECOND,"preview")),fixture_event(route(SECOND,"thumbnail")),
                    *[format_event(p,m,d) for p,(m,d) in data.items()]]
            log=directory/"events.log"
            def write(items):log.write_text("READY\n"+"\n".join(map(json.dumps,items))+"\n")
            write(events);verify(log,directory)
            for bad in (events[:-1],events[:-2]+list(reversed(events[-2:])),
                        events[:-1]+[dict(events[-1],mime="image/png")],
                        events[:-1]+[dict(events[-1],cookie_present=True)]):
                write(bad)
                with self.assertRaises(ValueError):verify(log,directory)
            (directory/"fixture.webp").write_bytes(b"invalid")
            with self.assertRaises(ValueError):load(directory)

if __name__=="__main__":unittest.main()
