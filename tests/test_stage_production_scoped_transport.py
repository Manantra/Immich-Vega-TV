# SPDX-License-Identifier: GPL-3.0-only
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("stage_scoped",ROOT/"scripts/stage-production-scoped-transport.py")
stage=importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)

class StageTest(unittest.TestCase):
    def fixture(self,tmp):
        p=Path(tmp)/"candidate";p.mkdir()
        (p/"package.json").write_text(json.dumps({"name":stage.PACKAGE,"kepler":{"projectType":"turbomodule"}}))
        (p/"CMakeLists.txt").write_text("kepler_add_turbo_module_library(ImmichScopedTransport SHARED sources)\n")
        source=p/"src/turbo-modules";source.mkdir(parents=True)
        (source/"ImmichScopedTransport.ts").write_text("// generated")
        generated=p/"kepler/turbo-modules/generated";generated.mkdir(parents=True)
        (generated/"ImmichScopedTransportSpec.h").write_text("openSession switchScope startRequest takeRequest releaseImage cancel closeSession")
        return p

    def test_exact_staging_excludes_fixture_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.fixture(tmp);stage.stage(p);stage.adapter(p)
            deps=p/"scoped-transport"
            expected=set(stage.SHARED)|{"HttpsTransport.h","HttpsTransport.cpp","OpenSSL.cmake","Curl.cmake","Cares.cmake",
                                      "Session.cpp","Session.h","ScopedTransportCore.h","ImageDimensions.h"}
            self.assertEqual({f.name for f in deps.iterdir()},expected)
            for name in ("ScopedTransportCore.h","ImageDimensions.h"):
                self.assertEqual((deps/name).read_bytes(),(stage.TRANSPORT/"scoped"/name).read_bytes())
            for name in stage.SHARED:
                self.assertEqual((deps/name).read_bytes(),(stage.CANDIDATE/name).read_bytes())
            for name in ("ImmichScopedTransport.h","ImmichScopedTransport.cpp"):
                self.assertEqual((p/"kepler/turbo-modules"/name).read_bytes(),(stage.TRANSPORT/"scoped"/name).read_bytes())
            self.assertIn("immich::candidate::transfer(easy, cancelled)",(deps/"HttpsTransport.cpp").read_text())
            self.assertIn("CURLOPT_SSL_VERIFYPEER, 1L",(deps/"HttpsTransport.cpp").read_text())
            self.assertIn("CURLOPT_FOLLOWLOCATION, 0L",(deps/"HttpsTransport.cpp").read_text())
            self.assertIn("-DENABLE_ARES=ON -DENABLE_THREADED_RESOLVER=OFF",(deps/"Curl.cmake").read_text())
            self.assertIn("ImmichScopedTransport",(deps/"Cares.cmake").read_text())
            self.assertNotIn("ImmichTransportProbe",(deps/"Cares.cmake").read_text())
            self.assertIn("9364b70a12eb59a06830fb488d9357f90100dff0d98b23ea3593a183d43e6f2f",(deps/"Cares.cmake").read_text())
            with self.assertRaises(ValueError):stage.stage(p)

    def test_wrong_identity_or_existing_build_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.fixture(tmp)
            (p/"build").mkdir()
            with self.assertRaises(ValueError):stage.stage(p)
            (p/"build").rmdir()
            (p/"package.json").write_text(json.dumps({"name":"@amazon-devices/immichtransportprobe"}))
            with self.assertRaises(ValueError):stage.stage(p)
            self.assertFalse((p/"scoped-transport").exists())

    def test_adapter_refuses_modified_core_and_missing_generated_method(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=self.fixture(tmp);stage.stage(p)
            spec=p/"kepler/turbo-modules/generated/ImmichScopedTransportSpec.h"
            spec.write_text("openSession")
            with self.assertRaises(ValueError):stage.adapter(p)
            spec.write_text("openSession switchScope startRequest takeRequest releaseImage cancel closeSession")
            header=p/"scoped-transport/ImageDimensions.h"
            original=header.read_bytes()
            header.write_text("modified")
            with self.assertRaises(ValueError):stage.adapter(p)
            header.write_bytes(original)
            (p/"scoped-transport/ScopedTransportCore.h").write_text("modified")
            with self.assertRaises(ValueError):stage.adapter(p)

if __name__=="__main__":
    unittest.main()
