# SPDX-License-Identifier: GPL-3.0-only
import hashlib
import importlib.util
import io
from pathlib import Path
import tarfile
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "source_draft", Path(__file__).resolve().parents[1] / "scripts/collect-source-draft.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class SourceDraftTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_reproducibility_and_member_manifest(self):
        a, b = self.root / "a.tar.gz", self.root / "b.tar.gz"
        files = {"project/source.txt": b"source", "notices/LICENSE": b"notice"}
        self.assertEqual(module.write_archive(a, files),
                         module.write_archive(b, dict(reversed(list(files.items())))))
        self.assertEqual(a.read_bytes(), b.read_bytes())
        with tarfile.open(a) as archive:
            manifest = archive.extractfile("SHA256SUMS").read().decode()
            self.assertEqual(set(archive.getnames()), set(files) | {"SHA256SUMS"})
            for name, data in files.items():
                self.assertEqual(archive.extractfile(name).read(), data)
                self.assertIn(hashlib.sha256(data).hexdigest() + "  " + name, manifest)

    def test_existing_output_preserved(self):
        path = self.root / "out.tar.gz"
        path.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            module.write_archive(path, {"file": b"new"})
        self.assertEqual(path.read_bytes(), b"existing")

    def test_unsafe_archive_paths_rejected(self):
        for name in ("../escape", "/absolute"):
            path = self.root / "out.tar.gz"
            with self.assertRaises(ValueError):
                module.write_archive(path, {name: b"bad"})
            self.assertFalse(path.exists())

    def test_reserved_manifest_rejected(self):
        with self.assertRaises(ValueError):
            module.write_archive(self.root / "out.tar.gz", {"SHA256SUMS": b"fake"})

    def test_invalid_commit_rejected_before_git(self):
        with self.assertRaises(ValueError):
            module.source_snapshot("HEAD", self.root, self.root)

if __name__ == "__main__":
    unittest.main()
