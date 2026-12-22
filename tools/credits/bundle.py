"""Collect actual upstream texts from a clean release environment for inspection."""

import importlib.metadata
import json
import re
import shutil
import sys
from pathlib import Path

NOTICE = re.compile(
    r"(?:licen[cs]es?|copying|copyright|notices?|third[-_ ]?party[-_ ]?(?:notices?|licen[cs]es?))"
    r"(?:[-_. ].*)?",
    re.IGNORECASE,
)


def safe_file(path, directory):
    return (
        path.is_file()
        and not path.is_symlink()
        and path.resolve().is_relative_to(directory.resolve())
    )


def npm_manifests(root):
    """Read the installed pnpm store. Leave out linked packages and duplicate peer contexts."""
    seen = set()
    store = root / "node_modules/.pnpm"
    for module in sorted(store.glob("*/node_modules")):
        # Package peers are symlinks (directory junctions on Windows). The
        # actual package is represented by its own directory in the store.
        for entry in sorted(module.iterdir()):
            manifests = (
                entry.glob("*/package.json")
                if entry.name.startswith("@")
                else (entry / "package.json",)
            )
            for path in manifests:
                if path.parent.is_symlink() or (
                    sys.version_info >= (3, 12) and path.parent.is_junction()
                ):
                    continue
                if not safe_file(path, module):
                    continue
                package = json.loads(path.read_bytes())
                key = ("npm", package["name"], package["version"])
                if key not in seen:
                    seen.add(key)
                    yield key, path.parent


def wheel_notices(dist):
    for item in dist.files or ():
        if not item.parts[0].endswith(".dist-info") or ".." in item.parts:
            continue
        if not (NOTICE.fullmatch(item.name) or item.parts[1:2] == ("licenses",)):
            continue
        source = Path(dist.locate_file(item))
        if safe_file(source, Path(dist.locate_file(item.parts[0]))):
            yield item.as_posix(), source


def sources(dist):
    urls = {}
    for entry in dist.metadata.get_all("Project-URL", []):
        label, _, url = entry.partition(",")
        url = url.strip()
        if re.fullmatch(r"https://[\w.-]+(?:/[\w./%-]*)?", url):
            urls[label.strip()] = url
    return urls


def copy_notices(folder, files):
    copied = {}
    # Assign names locally. Never create files at paths supplied by packages.
    for relative, source in sorted(files):
        folder.mkdir(exist_ok=True, parents=True)
        target = folder / f"{len(copied) + 1:03d}.txt"
        shutil.copyfile(source, target)
        copied[relative] = f"{folder.name}/{target.name}"
    return copied


def collect(root, output, metadata):
    installed = dict(npm_manifests(root))
    if not installed:
        raise ValueError(
            "No pnpm installation found. Use pnpm install --frozen-lockfile."
        )
    locked = {k for k in metadata if k[0] == "npm"}
    selected = sorted(locked & installed.keys())
    if not selected:
        raise ValueError("The installed packages do not match the lockfile.")
    output.mkdir(parents=True, exist_ok=False)
    report = []

    def add(key, files, metadata):
        texts = copy_notices(output / f"{len(report) + 1:04d}", files)
        report.append(
            {
                "ecosystem": key[0],
                "name": key[1],
                "version": key[2],
                "texts": texts,
                **metadata,
            }
        )

    for key in selected:
        folder = installed[key]
        files = [
            (p.name, p)
            for p in folder.iterdir()
            if NOTICE.fullmatch(p.name) and safe_file(p, folder)
        ]
        if key[1].startswith("@tiptap/") and key[2] == "2.27.2":
            files.append(("tiptap/LICENSE.md", root / "licenses/tiptap.txt"))
        license_id, repository = metadata[key]
        add(key, files, {"declared_license": license_id, "repository": repository})
    # Include every Python distribution, including platform-specific transitives.
    # Run in an isolated venv so unrelated packages do not enter the report.
    for dist in sorted(
        importlib.metadata.distributions(), key=lambda d: d.name.lower()
    ):
        name = re.sub("[-_.]+", "-", dist.name).lower()
        declared, repository = metadata.get(
            ("pypi", name, "==" + dist.version), (None, None)
        )
        add(
            ("pypi", dist.name, dist.version),
            wheel_notices(dist),
            {
                "project_urls": sources(dist),
                "license_expression": dist.metadata.get("License-Expression"),
                "declared_license": declared,
                "repository": repository,
            },
        )

    review = [
        f"{row['ecosystem']} {row['name']} {row['version']}"
        for row in report
        if not row["texts"]
    ]
    for path in (
        "LICENSE",
        "THIRD_PARTY_NOTICES.md",
        "docs/en/licensing.md",
        "docs/ru/licensing.md",
    ):
        (output / path).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(root / path, output / path)
    for filename in ("inter-OFL.txt", "lucide-react.txt", "tiptap.txt"):
        (output / "licenses").mkdir(exist_ok=True)
        shutil.copyfile(root / "licenses" / filename, output / "licenses" / filename)
    (output / "inventory.json").write_text(
        json.dumps(
            {
                "packages": report,
                "missing_texts": review,
                "npm_not_installed": sorted(locked - installed.keys()),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        f"Collected {len(report)} package records. Review {len(review)} missing texts in inventory.json."
    )
