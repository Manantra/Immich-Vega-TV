# SPDX-License-Identifier: GPL-3.0-only
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "stage_public_ca", Path(__file__).resolve().parents[1] / "scripts/stage-public-ca.py")
ca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ca)
DATA = b"-----BEGIN CERTIFICATE-----\nfixture\n-----END CERTIFICATE-----\n"

class PublicCATest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.destination = Path(self.temp.name) / "bundle.pem"

    def test_pinned_cache(self):
        self.destination.write_bytes(DATA)
        with patch.object(ca, "SHA256", hashlib.sha256(DATA).hexdigest()), patch.object(ca, "CERTIFICATES", 1), patch.object(ca.subprocess, "run") as run:
            ca.stage(self.destination)
            run.assert_not_called()

    def test_corrupt_cache_rejected(self):
        self.destination.write_bytes(b"corrupt")
        with patch.object(ca.subprocess, "run") as run, self.assertRaises(ValueError):
            ca.stage(self.destination)
        run.assert_not_called()

    def test_corrupt_download_not_installed(self):
        def download(args, **kwargs):
            Path(args[args.index("--output") + 1]).write_bytes(b"corrupt")
        with patch.object(ca.subprocess, "run", side_effect=download), self.assertRaises(ValueError):
            ca.stage(self.destination)
        self.assertFalse(self.destination.exists())

    def test_private_key_rejected_even_with_matching_hash(self):
        bad = DATA + b"-----BEGIN PRIVATE KEY-----"
        with patch.object(ca, "SHA256", hashlib.sha256(bad).hexdigest()), patch.object(ca, "CERTIFICATES", 1), self.assertRaises(ValueError):
            ca.verify(bad)

if __name__ == "__main__":
    unittest.main()
