# SPDX-License-Identifier: GPL-3.0-only
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "verify_ca_source", Path(__file__).resolve().parents[1] / "scripts/verify-ca-source.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class CASourceTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.output = self.root / "out"
        files = {"certdata.txt": b"fixture", "mk-ca-bundle.pl": b"converter", "COPYING": b"license"}
        self.inputs = {}
        for name, data in files.items():
            (self.source / name).write_bytes(data)
            self.inputs[name] = ("https://example.invalid/" + name, hashlib.sha256(data).hexdigest())
        self.original = ("## SHA256: " + self.inputs["certdata.txt"][1] + "\n").encode() + b"-----BEGIN CERTIFICATE-----\nfixture\n-----END CERTIFICATE-----\n"
        self.bundle = self.root / "bundle.pem"
        self.bundle.write_bytes(self.original)
        for obj, attr, value in ((module, "INPUTS", self.inputs),
                                 (module.ca, "SHA256", hashlib.sha256(self.original).hexdigest()),
                                 (module.ca, "CERTIFICATES", 1)):
            p = patch.object(obj, attr, value)
            p.start()
            self.addCleanup(p.stop)

    def convert(self, args, **kwargs):
        self.assertEqual(args, ["perl", "mk-ca-bundle.pl", "-n", "-q", "reproduced.pem"])
        self.assertEqual(int((kwargs["cwd"] / "certdata.txt").stat().st_mtime), module.TIMESTAMP)
        (kwargs["cwd"] / "reproduced.pem").write_bytes(self.original)

    def test_exact_reproduction_and_manifest(self):
        with patch.object(module.subprocess, "run", side_effect=self.convert):
            module.reproduce(self.source, self.bundle, self.output)
        self.assertEqual((self.output / "reproduced.pem").read_bytes(), self.original)
        for line in (self.output / "SHA256SUMS").read_text().splitlines():
            sha, name = line.split("  ")
            self.assertEqual(hashlib.sha256((self.output / name).read_bytes()).hexdigest(), sha)

    def test_modified_input_rejected_before_execution(self):
        (self.source / "mk-ca-bundle.pl").write_bytes(b"modified")
        with patch.object(module.subprocess, "run") as run, self.assertRaises(ValueError):
            module.reproduce(self.source, self.bundle, self.output)
        run.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_invalid_bundle_rejected_before_execution(self):
        self.bundle.write_bytes(b"modified")
        with patch.object(module.subprocess, "run") as run, self.assertRaises(ValueError):
            module.reproduce(self.source, self.bundle, self.output)
        run.assert_not_called()

    def test_regeneration_mismatch_rejected(self):
        def bad(args, **kwargs):
            (kwargs["cwd"] / "reproduced.pem").write_bytes(b"different")
        with patch.object(module.subprocess, "run", side_effect=bad), self.assertRaises(ValueError):
            module.reproduce(self.source, self.bundle, self.output)
        self.assertFalse(self.output.exists())

    def test_existing_destination_rejected(self):
        self.output.mkdir()
        with patch.object(module.subprocess, "run") as run, self.assertRaises(ValueError):
            module.reproduce(self.source, self.bundle, self.output)
        run.assert_not_called()

if __name__ == "__main__":
    unittest.main()
