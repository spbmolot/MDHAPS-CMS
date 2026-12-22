import tempfile
import unittest
import zipfile
from pathlib import Path

import manual
from source import sha256


class ManualTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.docs = Path(tmp.name) / "manual"
        self.output = Path(tmp.name) / "output"
        self.files = {
            "docs/manual.json": (
                b'{"published": ["en", "ru"], "pages": ["README"]}',
                0o644,
            )
        }
        for name in manual.REQUIRED | {"en/search.js", "ru/search.js"}:
            path = self.docs / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(name.encode())

    def test_bilingual_manual_and_checksum(self):
        path = manual.manual(self.docs, self.output, "1.0.0", self.files)
        with zipfile.ZipFile(path) as archive:
            for name in manual.REQUIRED:
                self.assertEqual(
                    archive.read("mdhaps-1.0.0-docs/" + name), name.encode()
                )
        self.assertEqual(
            path.with_suffix(".zip.sha256").read_bytes(),
            f"{sha256(path.read_bytes())}  {path.name}\n".encode(),
        )

    def test_every_language_gets_its_own_pages_and_search_index(self):
        self.files["docs/manual.json"] = (
            b'{"published": ["en", "ru", "ar"], "pages": ["README", "forms"]}',
            0o644,
        )
        for name in ["ar/index.html", "en/forms.html", "ru/forms.html", "ar/forms.html"]:
            path = self.docs / name
            path.parent.mkdir(exist_ok=True)
            path.write_text("content")
        with self.assertRaisesRegex(ValueError, "ar/search.js"):
            manual.manual(self.docs, self.output, "1.0.0", self.files)
        (self.docs / "ar/search.js").write_text("index")
        path = manual.manual(self.docs, self.output, "1.0.0", self.files)
        with zipfile.ZipFile(path) as archive:
            self.assertIn("mdhaps-1.0.0-docs/ar/forms.html", archive.namelist())

    def test_missing_language_or_runtime_file(self):
        (self.docs / "ru/index.html").unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            manual.manual(self.docs, self.output, "1.0.0", self.files)
        (self.docs / ".env").touch()
        with self.assertRaisesRegex(ValueError, "unsafe"):
            manual.manual(self.docs, self.output, "1.0.0", self.files)
        self.assertFalse(self.output.exists())

    def test_unpublished_or_stale_page_blocks_the_release(self):
        (self.docs / "en/private.html").write_text("draft")
        with self.assertRaisesRegex(ValueError, "Unexpected file"):
            manual.manual(self.docs, self.output, "1.0.0", self.files)
        self.assertFalse(self.output.exists())
