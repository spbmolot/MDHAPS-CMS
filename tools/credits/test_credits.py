"""Offline release checks. Run with python -m unittest discover -s tools/credits."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bundle
import generate


class CreditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manifest = self.root / "package.json"
        self.manifest.write_text('{"dependencies":{"@scope/lib":"^2.1"}}')
        self.lock = self.root / "pnpm-lock.yaml"
        self.lock.write_text(
            "lockfileVersion: '6.0'\npackages:\n"
            "  /@scope/lib@2.1.0(react@19.0.0):\n    dev: false\n"
            "  /@scope/lib@2.1.0(react@19.0.1):\n"
            "  /native@0.1.0:\n    optional: true\n"
        )

    def test_committed_index_matches_source_without_installing_packages(self):
        self.assertEqual(
            generate.render(generate.ROOT),
            (generate.ROOT / generate.INDEX).read_text(encoding="utf-8"),
        )

    def test_lock_deduplicates_peer_contexts_and_keeps_other_platforms(self):
        packages, direct = generate.node_packages(self.root)
        self.assertEqual(
            packages, {("npm", "@scope/lib", "2.1.0"), ("npm", "native", "0.1.0")}
        )
        self.assertEqual(direct, {"@scope/lib"})

    def test_unknown_lock_or_missing_dependency_is_rejected(self):
        self.manifest.write_text('{"devDependencies":{"unlisted":"1"}}')
        with self.assertRaisesRegex(ValueError, "unlisted"):
            generate.node_packages(self.root)
        self.lock.write_text("lockfileVersion: '9.0'\n")
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            generate.node_packages(self.root)

    def test_python_extras_and_optional_constraints(self):
        api = self.root / "core/api"
        api.mkdir(parents=True)
        (api / "pyproject.toml").write_text('[project]\ndependencies=["foo_bar>=1"]\n')
        (api / "requirements.txt").write_text("foo-bar[extra]==1.2\n")
        (api / "requirements-dev.txt").write_text(
            "-r requirements.txt\nBaz>=2,<4 # local note\n"
        )
        self.assertEqual(
            generate.python_packages(self.root),
            {("pypi", "foo-bar", "==1.2"), ("pypi", "baz", ">=2,<4")},
        )
        (api / "requirements.txt").write_text("-r unknown.txt\n")
        with self.assertRaisesRegex(ValueError, "unknown"):
            generate.python_packages(self.root)

    def test_unreviewed_versions_and_bad_links_block_generation(self):
        path = self.root / "registry.tsv"
        header = "ecosystem\tname\tversion\tlicense\trepository\n"
        line = "npm\tdemo\t2\tMIT\thttps://github.com/author/demo\n"
        expected = {("npm", "demo", "2")}
        path.write_text(header + line)
        self.assertEqual(set(generate.load_metadata(path, expected)), expected)
        for rows in (
            "",
            line * 2,
            line.replace("2", "3"),
            line.replace("MIT", "UNKNOWN"),
            line.replace("https://github.com", "http://example.invalid"),
        ):
            with self.subTest(rows=rows):
                path.write_text(header + rows)
                with self.assertRaises(ValueError):
                    generate.load_metadata(path, expected)

    def test_changed_notice_blocks_release(self):
        for filename in ("licenses", "core/api", "tests", "infra/docker"):
            (self.root / filename).mkdir(parents=True)
        source = generate.ROOT
        for path in ("pnpm-lock.yaml", "package.json", *generate.COMPOSE):
            shutil.copyfile(source / path, self.root / path)
        for path in ("requirements.txt", "requirements-dev.txt", "pyproject.toml"):
            shutil.copyfile(source / "core/api" / path, self.root / "core/api" / path)
        (self.root / "licenses/inter-OFL.txt").write_text("Incomplete notice")
        with self.assertRaisesRegex(ValueError, "fontsource"):
            generate.render(self.root)

    def test_bundle_selects_locked_packages_and_preserves_missing_texts(self):
        for item in (
            "LICENSE",
            generate.INDEX,
            "docs/en/licensing.md",
            "docs/ru/licensing.md",
            "licenses/inter-OFL.txt",
            "licenses/lucide-react.txt",
            "licenses/tiptap.txt",
        ):
            path = self.root / item
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("notice")
        base = self.root / "node_modules/.pnpm"
        locked = {
            ("npm", name, "1"): ("MIT", f"https://github.com/test/{name}")
            for name in ("demo", "sample", "optional")
        }
        for name in ("demo", "sample", "unrelated"):
            pkg = base / (name + "@1") / "node_modules" / name
            pkg.mkdir(parents=True)
            (pkg / "package.json").write_text(
                json.dumps({"name": name, "version": "1"})
            )
            (pkg / ".env").write_text("private")
            if name == "demo":
                (pkg / "NOTICE.md").write_bytes(b"Keep me")
        output = self.root / "output"
        with patch.object(bundle.importlib.metadata, "distributions", return_value=[]):
            bundle.collect(self.root, output, locked)
            with self.assertRaises(FileExistsError):
                bundle.collect(self.root, output, locked)
        inventory = json.loads((output / "inventory.json").read_bytes())
        self.assertEqual(inventory["missing_texts"], ["npm sample 1"])
        self.assertEqual(inventory["npm_not_installed"], [["npm", "optional", "1"]])
        self.assertEqual(inventory["packages"][0]["declared_license"], "MIT")
        self.assertEqual(len(inventory["packages"]), 2)
        self.assertEqual((output / "0001/001.txt").read_bytes(), b"Keep me")
        self.assertFalse(list(output.rglob(".env")))
