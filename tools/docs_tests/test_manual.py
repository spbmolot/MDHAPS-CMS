import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import docs  # noqa: E402


class PublishedManual(unittest.TestCase):
    def test_published_languages_and_entry_points(self):
        spec = docs.check()
        languages = {"en", "ru", "ar", "de", "es", "fr", "hi", "ja", "pt", "zh"}
        self.assertTrue(languages.issubset(spec["published"]))
        self.assertEqual(spec["locales"]["ar"][1], "rtl")
        for lang in spec["published"]:
            index = docs.ROOT / "docs" / lang / "README.md"
            chapters = docs.LINK.findall(index.read_text(encoding="utf-8"))
            self.assertEqual(chapters, [slug + ".md" for slug in spec["pages"][1:]])

    def test_translated_reference_and_order(self):
        import reference

        spec = json.loads((docs.ROOT / "docs/manual.json").read_text(encoding="utf-8"))
        ops = [("GET", "/sample", "id*"), ("POST", "/example", "—")]
        template = reference.render("en", ops)
        for lang in spec["published"]:
            with self.subTest(locale=lang):
                page = reference.render(lang, ops)
                self.assertEqual(docs.structure(page), docs.structure(template))
                self.assertIn("| `GET` | `/sample` | `id*` |", page)
                if lang != "en":
                    self.assertNotEqual(page, template)


class Manual(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.spec = {
            "locales": {
                "en": ["English", "ltr"],
                "ru": ["Русский", "ltr"],
                "ar": ["العربية", "rtl"],
            },
            "published": ["en", "ru"],
            "pages": ["README"],
        }
        self.spec["navigation"] = {
            lang: [lang] * 6 for lang in self.spec["locales"]
        }
        self.folder = self.root / "docs"
        for lang in self.spec["published"]:
            (self.folder / lang).mkdir(parents=True)
            (self.folder / lang / "README.md").write_text(
                f"# {lang}\n\n## test\n\n- `PORT`\n\n```sh\npnpm build\n```\n",
                encoding="utf-8",
            )
        self.config = self.folder / "manual.json"
        self.config.write_text(json.dumps(self.spec), encoding="utf-8")

    def test_valid_and_unpublished_drafts(self):
        docs.scaffold(self.root, "ar")
        self.assertEqual(docs.check(self.root), self.spec)
        with self.assertRaises(FileExistsError):
            docs.scaffold(self.root, "ar")
        self.spec["published"].append("ar")
        self.config.write_text(json.dumps(self.spec), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "pending"):
            docs.check(self.root)

    def test_drift(self):
        path = self.folder / "ru/README.md"
        source = path.read_text(encoding="utf-8")
        for token in ["## test", "pnpm build", "PORT", "```sh"]:
            with self.subTest(token=token):
                path.write_text(source.replace(token, ""), encoding="utf-8")
                with self.assertRaises(ValueError):
                    docs.check(self.root)

    def test_whitespace_does_not_count_as_translation(self):
        source = (self.folder / "en/README.md").read_text(encoding="utf-8")
        (self.folder / "ru/README.md").write_text(source + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "untranslated"):
            docs.check(self.root)

    def test_incomplete_navigation(self):
        self.spec["navigation"]["ar"].pop()
        self.config.write_text(json.dumps(self.spec), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "navigation labels for ar"):
            docs.check(self.root)

    def test_missing_page_and_invalid_links(self):
        for link in (
            "[link](../missing.md)",
            "[link](javascript:alert)",
            "[link](/root)",
        ):
            with self.assertRaises(ValueError):
                docs.links(self.root, self.folder / "x.md", link)
        (self.folder / "ru/README.md").unlink()
        with self.assertRaisesRegex(ValueError, "page mismatch"):
            docs.check(self.root)

    def test_cannot_overwrite_initial_languages_or_escape(self):
        for lang in ("en", "../x"):
            with self.assertRaises(ValueError):
                docs.scaffold(self.root, lang)
