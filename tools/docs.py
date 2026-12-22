"""Check the published manuals, start a translation or render the offline site."""
import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
PENDING = "<!-- translation pending -->"
LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
SLUG = re.compile(r"README|[a-z][a-z0-9-]*")


def structure(text):
    """Ignore translated prose, preserve Markdown structure and executable examples."""
    shapes, snippets, fences = [], [], []
    code = None
    new_paragraph = True
    for line in text.splitlines():
        if line.startswith("```"):
            if code is None:
                code = [line]
            else:
                fences.append("\n".join(code))
                code = None
        elif code is not None:
            code.append(line)
        elif line.strip():
            if line.startswith("|"):
                shapes.append(f"table-{line.count('|')}")
            elif match := re.match(r"^(#{1,6}|\d+\.|[-*])\s", line):
                shapes.append(match[1])
            elif new_paragraph:
                shapes.append("paragraph")
            snippets.extend(re.findall(r"`([^`]+)`", line))
        new_paragraph = not line.strip()
    if code is not None:
        raise ValueError("unclosed code fence")
    if shapes.count("#") != 1 or not text.startswith("# "):
        raise ValueError("one page title required")
    if PENDING in text:
        raise ValueError("translation pending")
    return shapes, fences, Counter(snippets), Counter(LINK.findall(text))


def links(root, path, text):
    for target in LINK.findall(text):
        url = urlsplit(target)
        if url.scheme in ("https", "http", "mailto"):
            continue
        if url.scheme or url.netloc or url.path.startswith("/"):
            raise ValueError(f"unsupported link {target}")
        if not url.path:
            continue
        dest = (path.parent / unquote(url.path)).resolve()
        if not dest.is_relative_to(root.resolve()) or not dest.is_file():
            raise ValueError(f"missing or external path {target}")


def front_matter(root, active):
    for name, target in (
        ("README", "README"),
        ("SECURITY", "security"),
        ("CONTRIBUTING", "contributing"),
    ):
        versions = []
        for suffix in ("", ".ru"):
            path = root / (name + suffix + ".md")
            body = path.read_text(encoding="utf-8")
            links(root, path, body)
            destinations = set(LINK.findall(body))
            for lang in active:
                if f"docs/{lang}/{target}.md" not in destinations:
                    raise ValueError(f"missing {lang} link in {path.name}")
            versions.append(
                structure(body.replace("docs/ru/", "docs/en/").replace(".ru.md", ".md"))
            )
        if versions[0] != versions[1]:
            raise ValueError(f"English/Russian entry points differ for {name}")


def check(root=ROOT):
    docs = root / "docs"
    spec = json.loads((docs / "manual.json").read_text(encoding="utf-8"))
    pages, active = spec["pages"], spec["published"]
    if not {"en", "ru"} <= set(active) or len(active) != len(set(active)):
        raise ValueError("English and Russian are required, each exactly once")
    if not pages or pages[0] != "README" or len(set(pages)) != len(pages):
        raise ValueError(
            "Start the table of contents with README and remove duplicates"
        )
    if not all(SLUG.fullmatch(page) and page != "index" for page in pages):
        raise ValueError("invalid page slug")
    for lang, (name, direction) in spec["locales"].items():
        labels = spec.get("navigation", {}).get(lang)
        if (
            not isinstance(labels, list)
            or len(labels) != 6
            or not all(isinstance(item, str) and item.strip() for item in labels)
        ):
            raise ValueError(f"invalid navigation labels for {lang}")
        if (
            not re.fullmatch("[a-z]{2}", lang)
            or not name
            or direction not in ("ltr", "rtl")
        ):
            raise ValueError(f"invalid locale {lang}")
    if not set(active) <= spec["locales"].keys():
        raise ValueError("unregistered published language")
    problems, original = [], {}
    if root == ROOT:
        front_matter(root, active)
        index = docs / "README.md"
        overview = index.read_text(encoding="utf-8")
        links(root, index, overview)
        destinations = set(LINK.findall(overview))
        for lang in active:
            if f"{lang}/README.md" not in destinations:
                problems.append(f"missing {lang} handbook link in docs/README.md")
    for lang in sorted(active, key=lambda lang: lang != "en"):
        folder = docs / lang
        found = {path.stem for path in folder.glob("*.md")}
        if found != set(pages):
            problems.append(f"{lang} page mismatch {sorted(found ^ set(pages))}")
        for page in pages:
            path = folder / (page + ".md")
            try:
                body = path.read_text(encoding="utf-8")
                detail = structure(body)
                links(root, path, body)
                if page == "README":
                    missing = {slug + ".md" for slug in pages[1:]} - set(detail[-1])
                    if missing:
                        problems.append(
                            f"{lang} missing chapters in index {sorted(missing)}"
                        )
                if lang == "en":
                    original[page] = (detail, body)
                elif page in original:
                    baseline, source = original[page]
                    if source.strip() == body.strip():
                        problems.append(f"{lang}/{page} untranslated")
                    for rule, want, got in zip(
                        ("structure", "examples", "inline code", "links"),
                        baseline,
                        detail,
                        strict=True,
                    ):
                        if want != got:
                            diff = (
                                f"{want - got} vs {got - want}"
                                if isinstance(want, Counter)
                                else ""
                            )
                            problems.append(
                                f"{lang}/{page} {rule} mismatch {diff[:360]}"
                            )
            except (OSError, ValueError) as e:
                problems.append(f"{lang}/{page} {e}")
    if problems:
        raise ValueError("\n".join(problems))
    return spec


def scaffold(root, lang):
    spec = check(root)
    if lang not in spec["locales"] or lang in spec["published"]:
        raise ValueError("Choose an unpublished locale from docs/manual.json")
    target = root / "docs" / lang
    target.mkdir(exist_ok=False)
    for page in spec["pages"]:
        src = root / "docs/en" / (page + ".md")
        (target / src.name).write_text(
            src.read_text(encoding="utf-8") + "\n" + PENDING + "\n", encoding="utf-8"
        )
    print(
        f"Translate docs/{lang}, remove the pending markers, then add {lang} to published."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["check", "build", "init"])
    parser.add_argument("locale", nargs="?")
    args = parser.parse_args()
    try:
        if args.command == "init":
            return scaffold(ROOT, args.locale)
        spec = check()
        print(
            f"Parity verified for {len(spec['pages'])} pages in {', '.join(spec['published'])}"
        )
        if args.command == "build":
            subprocess.run(["node", "tools/docs_site.cjs"], cwd=ROOT, check=True)
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
