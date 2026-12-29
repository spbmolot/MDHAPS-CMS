"""Cross-platform checks for the source release. No network or repository credentials."""

import io
import json
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

import source


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "repo"
        self.repo.mkdir()
        self.output = Path(tmp.name) / "release"
        source.git(self.repo, "init", "--quiet")
        source.git(self.repo, "config", "core.autocrlf", "false")
        source.git(self.repo, "config", "core.hooksPath", "disabled-hooks")
        for name in source.REQUIRED:
            self.write(name, name)
        deps = {"next": "16.5.3", "react": "19.3.1", "react-dom": "19.3.1"}
        self.write(
            "package.json",
            json.dumps(
                {
                    "version": "1.2.3",
                    "scripts": {"docs:build": "python tools/docs.py build"},
                    "devDependencies": {"markdown-it": "14.1.0"},
                    "packageManager": "pnpm@8.15.0",
                    "engines": {"node": ">=24.24.0 <25", "pnpm": "8.15.0"},
                    "pnpm": {"overrides": deps},
                }
            ),
        )
        self.write(
            "docs/manual.json",
            '{"published":["en","ru"],"pages":["README","releases"]}',
        )
        self.write(".node-version", "24.24.0\n")
        self.write("core/api/pyproject.toml", '[project]\nversion = "1.2.3"\n')
        self.write("core/api/app/__init__.py", '__version__ = "1.2.3"\n')
        for app in ("themes/default", "themes/studio", "core/admin"):
            self.write(f"{app}/package.json", json.dumps({"dependencies": deps}))
        self.write("docs/ru/проверка.md", "Проверка\n")
        self.write("data/database.sqlite", "private")
        self.write("content/uploads/file.jpg", "private")
        self.write("plugins/my-plugin/settings.json", "private")
        self.write("config/config.json", "private")
        self.write("tools/credits/catalog.json", "{}")
        source.git(self.repo, "add", "-f", ".")
        source.git(
            self.repo,
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.com",
            "-c",
            "commit.gpgSign=false",
            "commit",
            "--quiet",
            "-m",
            "fixture",
        )

    def write(self, name, contents):
        p = self.repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(contents.encode())

    def test_reproducible_and_clean_checkout(self):
        source.release(self.repo, self.output, "v1.2.3", build=True)
        self.write("core/api/.env", "private")
        self.write("docs/ru/проверка.md", "uncommitted")
        self.write("core/api/app/__init__.py", "uncommitted")
        source.git(self.repo, "add", "docs")
        other = self.output.with_name("other")
        source.release(self.repo, other, build=True)
        source.release(self.repo, self.output, "v1.2.3")
        for p in self.output.iterdir():
            self.assertEqual(p.read_bytes(), (other / p.name).read_bytes())
        manifest = json.loads((other / "manifest.json").read_bytes())
        self.assertEqual(
            set(manifest["files"]),
            source.REQUIRED | {"docs/ru/проверка.md", "tools/credits/catalog.json"},
        )
        with zipfile.ZipFile(other / "mdhaps-1.2.3.zip") as zi:
            self.assertEqual(
                zi.read("mdhaps-1.2.3/docs/ru/проверка.md"), "Проверка\n".encode()
            )
        with tarfile.open(other / "mdhaps-1.2.3.tar.gz") as tar:
            self.assertEqual(
                tar.getmember("mdhaps-1.2.3/deploy/installers/install.sh").mode, 0o755
            )

    def test_numbered_prereleases_only(self):
        _, files = source.snapshot(self.repo)
        for suffix in ("-beta.1", "-rc.12", "-beta", "-beta.0", "-rc.01", "+local", "-beta.1/other"):
            version = "1.2.3" + suffix
            inputs = files.copy()
            for name in ("package.json", "core/api/pyproject.toml", "core/api/app/__init__.py"):
                data, mode = files[name]
                inputs[name] = (data.replace(b"1.2.3", version.encode()), mode)
            if suffix in ("-beta.1", "-rc.12"):
                self.assertEqual(source.validate_versions(inputs, "v" + version)[0], version)
            else:
                with self.assertRaises(ValueError):
                    source.validate_versions(inputs, None)

    def test_versions(self):
        with self.assertRaisesRegex(ValueError, "Expected release tag"):
            source.release(self.repo, self.output, "v1.2.4", build=True)
        _, files = source.snapshot(self.repo)
        for path, data in [
            ("core/api/app/__init__.py", b'__version__ = "1.2.4"'),
            ("core/api/pyproject.toml", b'[project]\nversion="1.2.4"'),
            (".node-version", b"22.1.0"),
            ("themes/studio/package.json", b'{"dependencies":{"next":"15"}}'),
        ]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                source.validate_versions({**files, path: (data, 0o644)}, None)
        self.assertFalse(self.output.exists())

    def test_all_published_chapters_are_required(self):
        _, files = source.snapshot(self.repo)
        files["docs/manual.json"] = (
            b'{"published":["en","ru","ar"],"pages":["README"]}',
            0o644,
        )
        with self.assertRaisesRegex(ValueError, "docs/ar/README"):
            source.validate_versions(files, None)
        files["docs/ar/README.md"] = (b"# Draft\n<!-- translation pending -->", 0o644)
        with self.assertRaisesRegex(ValueError, "docs/ar/README"):
            source.validate_versions(files, None)
        files["docs/ar/README.md"] = ("# دليل".encode(), 0o644)
        self.assertEqual(source.validate_versions(files, None)[0], "1.2.3")

    def test_refuse_private_or_ambiguous_paths(self):
        for name in (
            "core/api/.env",
            "core/api/.env.production",
            "core/api/data/conf.json",
            "themes/site/secret.key",
            "docs/../outside",
            "core/api/venv/site.py",
            "docs/aux.md",
            "tools/a:b",
            "core/api/app.db",
            "deploy/.npmrc",
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                source.selected(name)

    def test_verify_rejects_corruption_and_stale_files(self):
        source.release(self.repo, self.output, build=True)
        with self.assertRaisesRegex(ValueError, "empty"):
            source.release(self.repo, self.output, build=True)
        unexpected = self.output / "debug.log"
        unexpected.touch()
        with self.assertRaisesRegex(ValueError, "four release files"):
            source.release(self.repo, self.output)
        unexpected.unlink()
        (self.output / "manifest.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "SHA256SUMS"):
            source.release(self.repo, self.output)

    def test_manifest_alone_cannot_approve_extra_archive_path(self):
        source.release(self.repo, self.output, build=True)
        with zipfile.ZipFile(self.output / "mdhaps-1.2.3.zip", "a") as zi:
            zi.writestr("mdhaps-1.2.3/core/api/.env", "private")
        self.recalculate_checksums()
        with self.assertRaisesRegex(ValueError, "archive paths"):
            source.release(self.repo, self.output)

    def test_renamed_or_replaced_files_cannot_pass_with_new_checksums(self):
        source.release(self.repo, self.output, build=True)
        path = self.output / "mdhaps-1.2.3.zip"
        with zipfile.ZipFile(io.BytesIO(path.read_bytes())) as old, zipfile.ZipFile(
            path, "w"
        ) as zi:
            for name in old.namelist():
                data = old.read(name)
                zi.writestr(
                    old.getinfo(name),
                    data if not name.endswith("/LICENSE") else b"licence",
                )
        self.recalculate_checksums()
        with self.assertRaisesRegex(ValueError, "permissions differ"):
            source.release(self.repo, self.output)

    def recalculate_checksums(self):
        names = ("mdhaps-1.2.3.zip", "mdhaps-1.2.3.tar.gz", "manifest.json")
        payload = {name: (self.output / name).read_bytes() for name in names}
        (self.output / "SHA256SUMS").write_bytes(source.checksums(payload))
