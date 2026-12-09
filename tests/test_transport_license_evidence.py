# SPDX-License-Identifier: GPL-3.0-only
import hashlib
import importlib.util
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "license_evidence", Path(__file__).resolve().parents[1] / "scripts/collect-transport-license-evidence.py")
evidence = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evidence)

def sha(data):
    return hashlib.sha256(data).hexdigest()

class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.out = self.root / "output"
        self.mpl = self.root / "mpl.txt"
        self.mpl.write_bytes(b"fixture MPL text")
        self.ca = self.root / "ca.pem"
        self.ca.write_bytes(b"-----BEGIN CERTIFICATE-----\nfixture\n-----END CERTIFICATE-----\n")
        releases = []
        for name, member, data in (
            ("curl.tar.xz", "curl-8.23.0/COPYING", b"fixture curl text"),
            ("openssl.tar.gz", "openssl-3.5.10/LICENSE.txt", b"fixture OpenSSL text"),
        ):
            archive = self.root / name
            with tarfile.open(archive, "w:xz" if name.endswith("xz") else "w:gz") as stream:
                info = tarfile.TarInfo(member)
                info.size = len(data)
                stream.addfile(info, io.BytesIO(data))
            releases.append((name, "https://example.invalid/" + name, sha(archive.read_bytes())))
        for obj, attr, value in (
            (evidence.sources, "RELEASES", releases),
            (evidence.ca, "SHA256", sha(self.ca.read_bytes())),
            (evidence.ca, "CERTIFICATES", 1),
            (evidence, "MPL_SHA256", sha(self.mpl.read_bytes())),
        ):
            p = patch.object(obj, attr, value)
            p.start()
            self.addCleanup(p.stop)

    def collect(self):
        evidence.collect(self.root, self.ca, self.mpl, self.out)

    def test_exact_license_bytes_and_manifest(self):
        self.collect()
        self.assertEqual((self.out / "curl-COPYING.txt").read_bytes(), b"fixture curl text")
        self.assertEqual((self.out / "OpenSSL-LICENSE.txt").read_bytes(), b"fixture OpenSSL text")
        self.assertEqual((self.out / "MPL-2.0.txt").read_bytes(), self.mpl.read_bytes())
        self.assertIn("NOT A RELEASE CLEARANCE", (self.out / "SOURCES.txt").read_text())
        for line in (self.out / "SHA256SUMS").read_text().splitlines():
            expected, filename = line.split("  ")
            self.assertEqual(sha((self.out / filename).read_bytes()), expected)
        self.assertEqual(len(list(self.out.iterdir())), 6)

    def test_optional_cares_exact_bytes(self):
        archive = self.root / "cares.tar.gz"
        with tarfile.open(archive, "w:gz") as stream:
            for name, data in (("LICENSE.md", b"fixture MIT text"), ("AUTHORS", b"fixture authors")):
                info = tarfile.TarInfo("c-ares-1.34.9/" + name)
                info.size = len(data)
                stream.addfile(info, io.BytesIO(data))
        with patch.object(evidence, "CARES_SHA256", sha(archive.read_bytes())):
            evidence.collect(self.root, self.ca, self.mpl, self.out, archive)
        self.assertEqual((self.out / "c-ares-LICENSE.md").read_bytes(), b"fixture MIT text")
        self.assertEqual((self.out / "c-ares-AUTHORS.txt").read_bytes(), b"fixture authors")
        self.assertIn("Optional diagnostic candidate", (self.out / "SOURCES.txt").read_text())
        for line in (self.out / "SHA256SUMS").read_text().splitlines():
            expected, filename = line.split("  ")
            self.assertEqual(sha((self.out / filename).read_bytes()), expected)
        self.assertEqual(len(list(self.out.iterdir())), 8)

    def test_modified_cares_rejected(self):
        archive = self.root / "cares.tar.gz"
        archive.write_bytes(b"modified")
        with self.assertRaises(ValueError):
            evidence.collect(self.root, self.ca, self.mpl, self.out, archive)
        self.assertFalse(self.out.exists())

    def test_modified_mpl_rejected(self):
        self.mpl.write_bytes(b"modified")
        with self.assertRaises(ValueError):
            self.collect()
        self.assertFalse(self.out.exists())

    def test_modified_ca_rejected(self):
        self.ca.write_bytes(b"modified")
        with self.assertRaises(ValueError):
            self.collect()
        self.assertFalse(self.out.exists())

    def test_modified_archive_rejected(self):
        (self.root / "curl.tar.xz").write_bytes(b"modified")
        with self.assertRaises(ValueError):
            self.collect()
        self.assertFalse(self.out.exists())

    def test_existing_destination_preserved(self):
        self.out.mkdir()
        (self.out / "keep").write_text("unchanged")
        with self.assertRaises(ValueError):
            self.collect()
        self.assertEqual((self.out / "keep").read_text(), "unchanged")

if __name__ == "__main__":
    unittest.main()
