# SPDX-License-Identifier: GPL-3.0-only
import copy
import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location("verify",Path(__file__).resolve().parents[1]/"scripts/verify-scoped-candidate.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class CandidateTest(unittest.TestCase):
    def manifest(self,arch):
        def rows(values):return [{"id":v} for v in sorted(values)]
        identity=m.IDENTITIES[arch]
        return {"schema-version":1,"package":{"id":identity},"os":{"version":{"min":"2.0","target":"2.0"}},
                "components":{"interactive":[{"id":identity+".main","runtime-module":m.RUNTIME,"launch-type":"singleton","categories":["com.amazon.category.main"]}]},
                "needs":{"module":rows(m.NEEDS)},"wants":{k:rows(v) for k,v in m.WANTS.items()},
                "offers":{"service":rows({"com.amazon.gipc.uuid.*"})}}
    def test_exact_manifest_for_each_architecture(self):
        for arch in m.IDENTITIES:m.validate_manifest(self.manifest(arch),arch)
        with self.assertRaises(ValueError):m.validate_manifest(self.manifest("aarch64"),"armv7")
    def test_minimal_network_manifest_has_no_network_manager_or_added_privileges(self):
        d=self.manifest("aarch64")
        d["package"]["id"]=m.MINIMAL_ID
        d["components"]["interactive"][0]["id"]=m.MINIMAL_ID+".main"
        del d["wants"]["module"]
        m.validate_manifest(d,"aarch64",True)
        with self.assertRaises(ValueError):m.validate_manifest(d,"aarch64")
        with self.assertRaises(ValueError):m.validate_manifest(d,"armv7",True)
        d["wants"]["module"]=[{"id":"/com.amazon.kepler.net.net_manager@INetManager"}]
        with self.assertRaises(ValueError):m.validate_manifest(d,"aarch64",True)
    def test_permission_and_component_changes_rejected(self):
        for action in (lambda d:d["wants"]["privilege"].append({"id":"extra"}),lambda d:d["offers"].update(module=[]),
                       lambda d:d["components"]["interactive"].append(copy.deepcopy(d["components"]["interactive"][0])),
                       lambda d:d["needs"]["module"].pop()):
            d=self.manifest("armv7");action(d)
            with self.assertRaises(ValueError):m.validate_manifest(d,"armv7")
    def test_package_file_list_exact(self):
        files=sorted(m.FILES|{"lib/armv7/libImmichScopedTransport.so"})
        m.validate_list("\n".join(files),"armv7")
        for changed in (files+["assets/private.pem"],files[:-1],files+[files[0]],files+["lib/armv7/libProbe.so"]):
            with self.assertRaises(ValueError):m.validate_list("\n".join(changed),"armv7")
    def test_wrong_elf_rejected(self):
        for arch,(kind,machine) in m.ELF.items():
            raw=bytearray(64);raw[:7]=b"\x7fELF"+bytes((kind,1,1));raw[16]=3;raw[18:20]=machine.to_bytes(2,"little")
            m.validate_elf(raw,arch)
            raw[18]=0
            with self.assertRaises(ValueError):m.validate_elf(raw,arch)
    def test_bundle_excludes_probe_markers(self):
        valid=b"ImmichScopedTransport immich-image-store-v1 login-disabled-note setup-login-locked"
        m.validate_bundle(valid)
        for data in (b"",valid+b" IMMICH_PRODUCTION_SCOPED_CHECK",valid+b" IMMICH_OFFLINE_NAV"):
            with self.assertRaises(ValueError):m.validate_bundle(data)
if __name__=="__main__":unittest.main()
