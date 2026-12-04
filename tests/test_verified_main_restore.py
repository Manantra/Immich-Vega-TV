# SPDX-License-Identifier: GPL-3.0-only
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from verified_main_restore import verify_digest, verify_restore, restore_main, check_mapping_absent
from run_native_lifecycle_probe import MAIN, PROBE, LAUNCHER, SERIAL, preflight_target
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

    def test_remaining_runners_fail_before_device_preflight(self):
        import run_native_lifecycle_probe as lifecycle
        import run_cares_vega_probe as cares
        import run_managed_recovery_probe as recovery
        cases=[
            (lifecycle,"preflight_target",{}),
            (lifecycle,"preflight_target",{"session_response":True}),
            (lifecycle,"preflight_target",{"managed_formats":True}),
            (cares,"preflight",{}),
            (cares,"preflight",{"managed_dns":True}),
            (recovery,"preflight",{"fixture_only":True}),
        ]
        for module,guard,kwargs in cases:
            with self.subTest(module=module.__name__,kwargs=kwargs),patch.object(module,guard) as check:
                with self.assertRaisesRegex(ValueError,"requires approval"):
                    module.run(self.root/"out",**kwargs)
                with self.assertRaisesRegex(ValueError,"Explicit restore"):
                    module.run(self.root/"out",allow_main_reinstall=True,**kwargs)
                with self.assertRaisesRegex(ValueError,"SHA-256 mismatch"):
                    module.run(self.root/"out",allow_main_reinstall=True,restore_package=self.pkg,restore_sha256="0"*64,**kwargs)
                check.assert_not_called()
        self.assertFalse((self.root/"out").exists())

    def test_shared_preflight_checks_simulator_identity_and_mapping(self):
        import json
        listing="List of devices attached\n"+SERIAL+" device\nemulator-5556 device"
        android="emulator-5556 device product:sdk_google_atv64_arm64 model:sdk_google_atv64_arm64 device:emu64a"
        info={"simulated":True,"profile":"tv","os":"vega","architecture":"aarch64","deviceName":SERIAL}
        def verify(target,serial=SERIAL,mapping="false"):
            with patch("run_native_lifecycle_probe.command",side_effect=[listing,android,serial]) as command,patch(
                 "run_native_lifecycle_probe.device",side_effect=[json.dumps(target),MAIN+"\n"+LAUNCHER,mapping]) as device:
                preflight_target(("18786",))
                command.assert_any_call("vega","exec","vda","-s",SERIAL,"get-serialno")
                device.assert_any_call("is-port-forwarded","--port","18786","--forward","false")
        verify(info)
        for key,value in (("simulated",False),("profile","phone"),("os","android"),("architecture","x86_64"),("deviceName","other")):
            with self.assertRaisesRegex(RuntimeError,"simulated ARM64"):
                verify(dict(info,**{key:value}))
        with self.assertRaisesRegex(RuntimeError,"serial mismatch"):verify(info,serial="other")
        with self.assertRaisesRegex(RuntimeError,"Existing reverse mapping"):verify(info,mapping="true")

    def test_restore_rechecks_digest_and_requires_visible_main_without_probe(self):
        with patch("verified_main_restore.command") as cmd:
            with self.assertRaises(ValueError):restore_main(self.pkg,"0"*64)
            cmd.assert_not_called()
        visible=MAIN+" x 123 x VISIBLE"
        with patch("verified_main_restore.command",side_effect=["installed",visible]) as cmd,patch("verified_main_restore.device",return_value=MAIN):
            restore_main(self.pkg,self.digest)
            self.assertEqual(cmd.call_args_list[0].args,("vega","run-app",str(self.pkg.resolve()),MAIN,"--deviceId",SERIAL))
            self.assertEqual(cmd.call_args_list[1].args,("vega","exec","vda","-s",SERIAL,"shell","vlcm list"))
        with patch("verified_main_restore.command",side_effect=["installed",visible]),patch("verified_main_restore.device",return_value=MAIN+"\n"+PROBE):
            with self.assertRaisesRegex(RuntimeError,"Unexpected installed apps"):restore_main(self.pkg,self.digest)
        with patch("verified_main_restore.device",return_value="true"):
            with self.assertRaisesRegex(RuntimeError,"mapping still present"):check_mapping_absent("18786")

if __name__=="__main__":unittest.main()
