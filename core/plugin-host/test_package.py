"""Run after building plugin-host. Only trusted repository code may be loaded."""
import json
import subprocess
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

    def test_incompatible_package_cannot_execute_or_replace_an_existing_archive(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            plugin = root / "test"
            plugin.mkdir()
            manifest = {
                "slug": "test",
                "name": "Test",
                "version": "1.2.3",
                "requires": {"pluginApi": ">=9.0.0"},
            }
            (plugin / "plugin.json").write_text(json.dumps(manifest), encoding="utf-8")
            marker = root / "unexpected"
            (plugin / "index.js").write_text(
                f'require("node:fs").writeFileSync({json.dumps(str(marker))}, "loaded");',
                encoding="utf-8",
            )
            archive = root / "plugin-test-v1.2.3.zip"
            archive.write_bytes(b"existing")
            with self.assertRaises(subprocess.CalledProcessError):
                package("plugin-test-v1.2.3", root, root)
            self.assertFalse(marker.exists())
            self.assertEqual(archive.read_bytes(), b"existing")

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
