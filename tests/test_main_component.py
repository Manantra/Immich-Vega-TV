# SPDX-License-Identifier: GPL-3.0-only
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "main-component.py"
PREFIX = "com.manantra.immichvegatv"

class MainComponentTests(unittest.TestCase):
    def run_manifest(self, content):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "manifest.toml"
            path.write_text(content)
            return subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True, text=True)
    def test_selects_main_category(self):
        result = self.run_manifest(f'''
[[components.interactive]]
id = "{PREFIX}.secondary"
[[components.interactive]]
id = "{PREFIX}.main"
categories = ["com.amazon.category.main"]
''')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), PREFIX + ".main")
    def test_accepts_single_interactive_component(self):
        result = self.run_manifest(f'[[components.interactive]]\nid = "{PREFIX}.custom"\n')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), PREFIX + ".custom")
    def test_rejects_ambiguous_or_foreign_component(self):
        for manifest in [
            "",
            '[[components.interactive]]\nid = "com.other.app.main"\n',
            f'[[components.interactive]]\nid = "{PREFIX}.one"\n[[components.interactive]]\nid = "{PREFIX}.two"\n',
        ]:
            self.assertNotEqual(self.run_manifest(manifest).returncode, 0)

if __name__ == "__main__":
    unittest.main()
