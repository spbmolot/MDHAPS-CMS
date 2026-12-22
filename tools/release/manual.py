"""Package the generated offline manual as an independent Release download."""

import io
import json
import zipfile
from pathlib import Path

from source import (
    ROOT,
    add_zip_member,
    checksums,
    selected,
    snapshot,
    validate_versions,
)

REQUIRED = {
    "index.html",
    "manual.js",
    "manual.css",
    "ru/index.html",
    "en/index.html",
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "licenses/inter-OFL.txt",
    "licenses/lucide-react.txt",
    "licenses/tiptap.txt",
}


def manual(folder: Path, output: Path, version: str, files):
    spec = json.loads(files["docs/manual.json"][0])
    expected = REQUIRED | {
        p for p in files if p.startswith("licenses/") and p.endswith(".txt")
    }
    for locale in spec["published"]:
        expected.add(f"{locale}/search.js")
        for page in spec["pages"]:
            name = "index" if page == "README" else page
            expected.add(f"{locale}/{name}.html")

    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Run pnpm docs:build first")
    members = {}
    for path in sorted(folder.rglob("*"), key=lambda p: p.as_posix()):
        name = path.relative_to(folder).as_posix()
        if path.is_symlink() or path.resolve() != folder.resolve() / name:
            raise ValueError(f"Unexpected link in the manual: {name}")
        if path.is_dir():
            continue
        selected("docs/" + name)
        if name not in expected:
            raise ValueError(f"Unexpected file in the manual: {name}")
        members[name] = path.read_bytes()
    missing = expected - {name for name, data in members.items() if data.strip()}
    if missing:
        raise ValueError(f"Missing manual files: {', '.join(sorted(missing))}")

    prefix = f"mdhaps-{version}-docs"
    filename = f"{prefix}.zip"
    data = io.BytesIO()
    with zipfile.ZipFile(data, mode="w") as archive:
        for name, content in members.items():
            add_zip_member(archive, f"{prefix}/{name}", content)
    with zipfile.ZipFile(data) as archive:
        if archive.testzip() is not None:
            raise ValueError("Offline manual did not pass ZIP verification")
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError(f"Expected an empty directory at {output}")
    (output / filename).write_bytes(data.getvalue())
    (output / f"{filename}.sha256").write_bytes(checksums({filename: data.getvalue()}))
    return output / filename


if __name__ == "__main__":
    _, files = snapshot(ROOT)
    version, _, _ = validate_versions(files, None)
    print(manual(ROOT / "dist/docs", ROOT / "dist/manual", version, files))
