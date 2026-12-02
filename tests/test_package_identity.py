# SPDX-License-Identifier: GPL-3.0-only
import importlib.util
from pathlib import Path
import unittest
import tomllib

spec = importlib.util.spec_from_file_location(
    "package_identity", Path(__file__).resolve().parents[1] / "scripts/configure-package.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

SOURCE = """[package]
id = "com.manantra.immichvegatv"
title = "Basic UI React Native Application" # retain comment
[os.version]
min = "2.0"
target = "2.0"
[[components.interactive]]
id = "com.manantra.immichvegatv.main"
title = "Do not change this component"
"""


class PackageIdentityTest(unittest.TestCase):
    def test_title_only(self):
        changed = mod.set_title(SOURCE)
        self.assertIn('title = "Immich Vega TV" # retain comment', changed)
        expected = tomllib.loads(SOURCE)
        expected["package"]["title"] = mod.TITLE
        self.assertEqual(tomllib.loads(changed), expected)

    def test_idempotent(self):
        changed = mod.set_title(SOURCE)
        self.assertEqual(mod.set_title(changed), changed)

    def test_wrong_identity_rejected(self):
        with self.assertRaises(ValueError):
            mod.set_title(SOURCE.replace("com.manantra.immichvegatv", "com.other.app"))

    def test_missing_title_rejected(self):
        with self.assertRaises(ValueError):
            mod.set_title(SOURCE.replace('title = "Basic UI React Native Application" # retain comment', ""))


if __name__ == "__main__":
    unittest.main()
