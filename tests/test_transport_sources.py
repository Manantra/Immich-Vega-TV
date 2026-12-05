# SPDX-License-Identifier: GPL-3.0-only
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "stage_transport", Path(__file__).resolve().parents[1] / "scripts/stage-transport-sources.py")
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)

DATA = b"synthetic release fixture"
RELEASE = ("fixture.tar.xz", "https://example.invalid/fixture.tar.xz",
           hashlib.sha256(DATA).hexdigest())


class ArchiveVerificationTest(unittest.TestCase):
    def test_valid_cached_archive_no_download(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root)
            (directory / RELEASE[0]).write_bytes(DATA)
            with patch.object(stage, "RELEASES", (RELEASE,)), patch.object(stage.subprocess, "run") as run:
                stage.stage(directory)
                run.assert_not_called()

    def test_invalid_cached_archive_fails_closed(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root)
            (directory / RELEASE[0]).write_bytes(b"corrupt")
            with patch.object(stage, "RELEASES", (RELEASE,)), patch.object(stage.subprocess, "run") as run:
                with self.assertRaises(ValueError):
                    stage.stage(directory)
                run.assert_not_called()

    def test_unverified_download_never_becomes_cached(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root)
            def download(args, **kwargs):
                Path(args[args.index("--output") + 1]).write_bytes(b"corrupt")
            with patch.object(stage, "RELEASES", (RELEASE,)), patch.object(stage.subprocess, "run", side_effect=download):
                with self.assertRaises(ValueError):
                    stage.stage(directory)
            self.assertFalse((directory / RELEASE[0]).exists())


if __name__ == "__main__":
    unittest.main()
