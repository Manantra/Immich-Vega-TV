# SPDX-License-Identifier: GPL-3.0-only
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("stage_multi",ROOT/"scripts/stage-multi-https.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class StageTest(unittest.TestCase):
    def test_only_driver_changes(self):
        src=(ROOT/"native/transport/HttpsTransport.cpp").read_text()
        result=module.candidate(src)
        self.assertIn("immich::candidate::transfer(easy, cancelled)",result)
        self.assertNotIn("curl_easy_perform(",result)
        driver="""    const auto transfer = immich::candidate::transfer(easy, cancelled);
    if (transfer.cancelled || cancelled.load()) return {Error::cancelled, 0, {}};
    if (transfer.setupFailed || !easy) return {};
    const auto result = transfer.code;"""
        recovered=result.replace('\n#include "MultiTransfer.h"','').replace(driver,'    const auto result = curl_easy_perform(easy.get());')
        self.assertEqual(recovered,src)
    def test_missing_or_duplicate_anchors(self):
        src=(ROOT/"native/transport/HttpsTransport.cpp").read_text()
        for bad in (src.replace("curl_easy_perform","other"),src+src):
            with self.assertRaises(ValueError):
                module.candidate(bad)
    def test_fresh_output_and_exact_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"candidate"
            module.generate(out)
            self.assertEqual((out/"HttpsTransport.h").read_bytes(),(ROOT/"native/transport/HttpsTransport.h").read_bytes())
            self.assertEqual((out/"MultiTransfer.h").read_bytes(),(ROOT/"tests/cares-vega/MultiTransfer.h").read_bytes())
            with self.assertRaises(FileExistsError):
                module.generate(out)
if __name__=="__main__":
    unittest.main()
