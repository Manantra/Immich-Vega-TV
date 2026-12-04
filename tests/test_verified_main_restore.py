# SPDX-License-Identifier: GPL-3.0-only
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from verified_main_restore import verify_digest, verify_restore
from run_native_lifecycle_probe import MAIN
from run_managed_memory_controls import run as memory_run
from run_scoped_bridge_probe import run as scoped_run

class RestoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pkg = self.root / "immichvegatv_aarch64.vpkg"
        self.pkg.write_bytes(b"synthetic test package")
        self.digest = hashlib.sha256(self.pkg.read_bytes()).hexdigest()

    def test_digest_requires_explicit_regular_package(self):
        self.assertEqual(verify_digest(self.pkg,self.digest),self.pkg.resolve())
        for package,digest in ((None,self.digest),(self.pkg,None),(self.pkg,"wrong"),
                               (self.pkg,"0"*64),(self.root,self.digest)):
            with self.assertRaises(ValueError):verify_digest(package,digest)
        alias = self.root/"alias"
        alias.mkdir()
        link = alias/self.pkg.name
        link.symlink_to(self.pkg)
        with self.assertRaises(ValueError):verify_digest(link,self.digest)
        self.pkg.write_bytes(b"changed")
        with self.assertRaises(ValueError):verify_digest(self.pkg,self.digest)

    def test_all_modes_fail_before_device_preflight_without_explicit_admission(self):
        with patch("run_managed_memory_controls.preflight") as preflight:
            for mode in ("transport","scoped-gallery-long","asset"):
                with self.assertRaisesRegex(ValueError,"requires approval"):
                    memory_run(self.root/"out",mode)
                with self.assertRaisesRegex(ValueError,"Explicit restore"):
                    memory_run(self.root/"out",mode,allow_main_reinstall=True)
            preflight.assert_not_called()
        with patch("run_scoped_bridge_probe.preflight") as preflight:
            with self.assertRaisesRegex(ValueError,"explicit approval"):
                scoped_run(self.root/"out")
            with self.assertRaisesRegex(ValueError,"Explicit restore"):
                scoped_run(self.root/"out",allow_main_reinstall=True)
            preflight.assert_not_called()
        self.assertFalse((self.root/"out").exists())

    def test_bad_validation_contents_and_identity_are_rejected(self):
        contents="lib/aarch64/libImmichTransport.so\nassets/immich-public-ca.pem"
        def fake(*args,**kwargs):
            if args[3]=="validate":return "ABI validation passed"
            if args[3]=="show-contents":return contents
            if args[3]=="dump":
                Path(args[-1]).write_text('[package]\nid="wrong"\n[[components.interactive]]\nid="wrong.main"\n')
                return ""
            raise AssertionError(args)
        with patch("verified_main_restore.command",return_value="validation failed"):
            with self.assertRaisesRegex(ValueError,"validation failed"):
                verify_restore(self.pkg,self.digest)
        with patch("verified_main_restore.command",side_effect=fake):
            with self.assertRaisesRegex(ValueError,"Unexpected package identity"):
                verify_restore(self.pkg,self.digest)
            for extra in ("\nassets/test-ca.pem","\nlib/aarch64/libImmichTransportProbe.so","\nassets/test.key"):
                with patch("verified_main_restore.command",side_effect=["ABI validation passed",contents+extra]):
                    with self.assertRaises(ValueError):verify_restore(self.pkg,self.digest)
        # No device operations can be reached by the verifier.
        with patch("verified_main_restore.command") as cmd:
            with self.assertRaises(ValueError):verify_restore(self.pkg,"0"*64)
            cmd.assert_not_called()

if __name__=="__main__":unittest.main()
