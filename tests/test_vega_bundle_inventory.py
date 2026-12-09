# SPDX-License-Identifier: GPL-3.0-only
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "inventory", Path(__file__).resolve().parents[1] / "scripts/inventory-vega-bundle.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class InventoryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.release = "build/lib/rn-bundles/Release/"
        self.map = "build/debugging/Release/srcmap/index.bundle.map"
        self.package("node_modules/parent/node_modules/dep", "dep", "2.0", "MIT")
        self.package("node_modules/system", "system", "3.0+build", "See license in LICENSE")
        self.package("node_modules/dev-only", "dev-only", "1.0", "MIT")
        self.write("src/App.tsx", b"app")
        self.write("node_modules/parent/node_modules/dep/file.js", b"fixture")
        self.write("node_modules/parent/node_modules/dep/LICENSE", b"license fixture")
        self.sources = ["__prelude__", "src/App.tsx", "node_modules/parent/node_modules/dep/file.js"]
        self.set_map()
        self.json("package-lock.json", {"packages": {
            "node_modules/parent/node_modules/dep": {"version": "2.0"},
            "node_modules/system": {"version": "3.0"},
        }})
        self.json(self.release + "system-bundle-app-dependencies.json", {"system": "3.0+build"})
        self.json(self.release + "keplerscript-app-system-bundles-config.json",
                  {"systemBundles": {"common": ["system.hermes.bundle"]}})
        self.write(self.release + "index.bundle", b"javascript")
        self.write(self.release + "index.hermes.bundle", b"hermes")

    def write(self, name, data):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def json(self, name, data):
        self.write(name, json.dumps(data).encode())

    def package(self, path, name, version, license):
        self.json(path + "/package.json", dict(name=name, version=version, license=license))

    def set_map(self):
        self.json(self.map, {"version": 3, "sources": self.sources})

    def test_inventory_separates_system_and_bundled_packages(self):
        result = module.inventory(self.root)
        self.assertEqual(result["mapped_source_count"], 3)
        self.assertEqual(result["project_sources"], 1)
        self.assertEqual(result["generated_preludes"], 1)
        self.assertEqual(len(result["bundled_packages"]), 1)
        p = result["bundled_packages"][0]
        self.assertEqual(p["name"], "dep")
        self.assertEqual(p["package_path"], "node_modules/parent/node_modules/dep")
        self.assertEqual(p["license_files"][0]["name"], "LICENSE")
        self.assertEqual(p["mapped_sources"], 1)
        s = result["system_dependencies"][0]
        self.assertEqual(s["installed_version"], "3.0+build")
        self.assertEqual(s["lock_version"], "3.0")
        self.assertEqual(s["license_files"], [])
        self.assertNotIn("dev-only", json.dumps(result))
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_system_version_mismatch_rejected(self):
        self.json(self.release + "system-bundle-app-dependencies.json", {"system": "4.0"})
        with self.assertRaises(ValueError):
            module.inventory(self.root)

    def test_missing_source_rejected(self):
        self.sources.append("missing.js")
        self.set_map()
        with self.assertRaises(FileNotFoundError):
            module.inventory(self.root)

    def test_external_source_rejected(self):
        self.sources.append(str(Path(__file__).resolve()))
        self.set_map()
        with self.assertRaises(ValueError):
            module.inventory(self.root)

    def test_unsupported_map_rejected(self):
        self.json(self.map, {"version": 3, "sections": [{"map": {}}]})
        with self.assertRaises(ValueError):
            module.inventory(self.root)

if __name__ == "__main__":
    unittest.main()
