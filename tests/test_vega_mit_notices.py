# SPDX-License-Identifier: GPL-3.0-only
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "mit_notices", Path(__file__).resolve().parents[1] / "scripts/collect-vega-mit-notices.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def sha(data):
    return hashlib.sha256(data).hexdigest()

class NoticesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / "project"
        self.upstream = self.root / "upstream"
        self.upstream.mkdir()
        self.out = self.root / "out"
        self.records = []
        reviewed = []
        for name, version, path, filename in (
            ("test-mit", "1.0", "node_modules/test-mit", "mit.txt"),
            (module.POLYFILLS, "0.83.0", "node_modules/poly", "poly.txt"),
        ):
            pkg = self.project / path
            pkg.mkdir(parents=True)
            data = name.encode()
            if name == module.POLYFILLS:
                (self.upstream / "LICENSE").write_bytes(data)
                (self.upstream / "console.js").write_bytes(b"fixture")
                (pkg / "console.js").write_bytes(b"fixture")
            else:
                (pkg / "LICENSE").write_bytes(data)
            reviewed.append((name, version, sha(data), filename))
            self.records.append(dict(name=name, installed_version=version, package_path=path,
                                     declared_license="MIT", mapped_sources=1))
        inventory = dict(bundled_packages=self.records, sha256=dict(source_map="a", hermes_bundle="b", package_lock="c"))
        for obj, attr, value in ((module, "REVIEWED", reviewed),
                                 (module, "POLYFILLS_FILES", {"console.js": sha(b"fixture")}),
                                 (module.bundle, "inventory", lambda _: inventory)):
            p = patch.object(obj, attr, value)
            p.start()
            self.addCleanup(p.stop)

    def collect(self):
        module.collect(self.project, self.upstream, self.out)

    def test_exact_bytes_and_hash_manifest(self):
        self.collect()
        self.assertEqual((self.out / "mit.txt").read_bytes(), b"test-mit")
        self.assertEqual((self.out / "poly.txt").read_bytes(), module.POLYFILLS.encode())
        for line in (self.out / "SHA256SUMS").read_text().splitlines():
            expected, name = line.split("  ")
            self.assertEqual(sha((self.out / name).read_bytes()), expected)

    def test_version_change_rejected(self):
        self.records[0]["installed_version"] = "2.0"
        with self.assertRaises(ValueError):
            self.collect()
        self.assertFalse(self.out.exists())

    def test_modified_polyfill_rejected(self):
        (self.project / "node_modules/poly/console.js").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.collect()
        self.assertFalse(self.out.exists())

    def test_modified_license_rejected(self):
        (self.project / "node_modules/test-mit/LICENSE").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.collect()

    def test_existing_destination_rejected(self):
        self.out.mkdir()
        with self.assertRaises(ValueError):
            self.collect()

if __name__ == "__main__":
    unittest.main()
