"""Run after building plugin-host. Only trusted repository code may be loaded."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from package_plugin import PLUGINS, package


class PluginArchiveTests(unittest.TestCase):
    def test_examples(self):
        with TemporaryDirectory() as tmp:
            for plugin in PLUGINS.glob("*/plugin.json"):
                spec = json.loads(plugin.read_text(encoding="utf-8"))
                tag = f"plugin-{spec['slug']}-v{spec['version']}"
                artifact = package(tag, PLUGINS, Path(tmp))
                with ZipFile(artifact) as bundle:
                    self.assertIn(f"{spec['slug']}/plugin.json", bundle.namelist())
                    self.assertTrue(
                        all(
                            name.startswith(spec["slug"] + "/")
                            for name in bundle.namelist()
                        )
                    )
                first = artifact.read_bytes()
                self.assertEqual(package(tag, PLUGINS, Path(tmp)).read_bytes(), first)

    def test_wrong_version_and_escaping_main(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                package("plugin-seo-v999.0.0", PLUGINS, root)
            plugin = root / "test"
            plugin.mkdir()
            (plugin / "plugin.json").write_text(
                json.dumps({"slug": "test", "version": "1.2.3", "main": "../other.js"})
            )
            with self.assertRaises(ValueError):
                package("plugin-test-v1.2.3", root, root)


if __name__ == "__main__":
    unittest.main()
