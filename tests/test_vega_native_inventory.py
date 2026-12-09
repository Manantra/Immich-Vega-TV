# SPDX-License-Identifier: GPL-3.0-only
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "native_inventory", Path(__file__).resolve().parents[1] / "scripts/inventory-vega-native.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class NativeInventoryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / "project"
        sdk_lib = self.root / "sdk/packages/Fixture/Fixture-1.0/lib/libFixture.a"
        sdk_lib.parent.mkdir(parents=True)
        sdk_lib.write_bytes(b"sdk fixture")
        for arch in module.ARCHES:
            folder = self.project / "build/private/vodka" / (arch + "-release") / "root_fixture"
            folder.mkdir(parents=True)
            (folder / "libcurl.a").write_bytes(b"curl fixture")
            (folder / "build.ninja").write_text(
                "build libImmichTransport.so: LINK source.o\n"
                "  LANGUAGE_COMPILE_FLAGS = -Wl,--start-group,-Bstatic,-lc++,-Bdynamic,--end-group -static-libgcc\n"
                f"  LINK_LIBRARIES = {sdk_lib} libcurl.a -lpthread -ldl\n\n"
            )
            binary = self.project / "build" / (arch + "-release") / "lib/libImmichTransport.so"
            binary.parent.mkdir(parents=True)
            binary.write_bytes(arch.encode())
        self.tool = self.root / "llvm-readobj"
        self.tool.write_text("#!/bin/sh\n"
                             '[ "${0##*/}" = llvm-readelf ] || exit 3\n'
                             'printf "  0x1 (NEEDED) Shared library: [libc.so.6]\\n"\n')
        self.tool.chmod(0o755)
        self.readelf = self.root / "llvm-readelf"
        self.readelf.symlink_to(self.tool.name)

    def test_inventory_preserves_tool_name_and_separates_link_evidence(self):
        result = module.inventory(self.project, self.readelf)
        self.assertEqual(set(result["architectures"]), set(module.ARCHES))
        for entry in result["architectures"].values():
            self.assertEqual(entry["elf_needed"], ["libc.so.6"])
            self.assertEqual(entry["explicit_libraries"][0]["sdk_package"], "Fixture/Fixture-1.0")
            self.assertEqual(entry["explicit_libraries"][1]["kind"], "static-archive")
            self.assertIsNone(entry["explicit_libraries"][1]["sdk_package"])
            self.assertEqual(entry["driver_runtime_requests"], ["c++", "gcc/compiler-runtime (driver-selected)"])
            self.assertEqual(entry["library_switches"], ["-lpthread", "-ldl"])
            self.assertEqual(len(entry["module_sha256"]), 64)
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_exact_scoped_module_single_architecture(self):
        folder = self.project / "build/private/vodka/aarch64-release/root_fixture"
        n = folder / "build.ninja"
        n.write_text(n.read_text().replace("libImmichTransport.so", "libImmichScopedTransport.so"))
        b = self.project / "build/aarch64-release/lib/libImmichTransport.so"
        b.rename(b.with_name("libImmichScopedTransport.so"))
        result = module.inventory(self.project,self.readelf,"ImmichScopedTransport",["aarch64"])
        self.assertEqual(result["module"],"ImmichScopedTransport")
        self.assertEqual(set(result["architectures"]),{"aarch64"})
        for arches in ([],["aarch64","aarch64"],["invalid"],["armv7"]):
            with self.assertRaises(ValueError):
                module.inventory(self.project,self.readelf,"ImmichScopedTransport",arches)
        with self.assertRaises(ValueError):
            module.inventory(self.project,self.readelf,"../fixture",["aarch64"])

    def test_missing_and_duplicate_elf_dependencies_rejected(self):
        for output in ("", "(NEEDED) [libc.so.6]\n(NEEDED) [libc.so.6]"):
            with self.assertRaises(ValueError):
                module.needed(output)

    def test_absolute_elf_dependency_rejected(self):
        with self.assertRaises(ValueError):
            module.needed("(NEEDED) [/tmp/lib.so]")

    def test_ambiguous_link_target_rejected(self):
        with self.assertRaises(ValueError):
            module.link_fields("build libImmichTransport.so: LINK\nbuild libImmichTransport.so: LINK")

    def test_unrecognized_link_argument_rejected(self):
        n = next((self.project / "build/private/vodka/aarch64-release").glob("root_*/build.ninja"))
        n.write_text(n.read_text().replace("-ldl", "unknown-input"))
        with self.assertRaises(ValueError):
            module.inventory(self.project, self.readelf)

if __name__ == "__main__":
    unittest.main()
