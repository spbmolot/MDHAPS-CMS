"""Build a deterministic, directly extractable plugin archive and test it with plugin-host."""
import argparse
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
PLUGINS = HERE.parents[1] / "examples" / "plugins"
TAG = re.compile(
    r"plugin-([a-z0-9][a-z0-9-]{0,63})-v([0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?)"
)


def package(tag: str, source: Path, output: Path) -> Path:
    match = TAG.fullmatch(tag)
    if not match:
        raise ValueError("Expected plugin-<slug>-v<version>")
    slug, version = match.groups()
    root = source.resolve() / slug
    if root.is_symlink() or root.resolve() != root:
        raise ValueError("Invalid plugin directory")

    def read(name: str) -> bytes:
        if not re.fullmatch(r"(?:[\w-]+/)*[\w-]+(?:\.[\w-]+)*", name):
            raise ValueError("Invalid plugin file name")
        file = root / name
        if file.is_symlink() or file.resolve() != file or not file.is_file():
            raise ValueError(f"Missing or linked file: {name}")
        return file.read_bytes()

    manifest = json.loads(read("plugin.json"))
    if (manifest.get("slug"), manifest.get("version")) != (slug, version):
        raise ValueError("Tag does not match plugin.json")
    runtime = manifest.get("runtime", "node")
    if runtime not in ("node", "python"):
        raise ValueError("Unsupported runtime")
    main = manifest.get("main", "index.py" if runtime == "python" else "index.js")
    extra = manifest.get("releaseFiles", [])
    if not isinstance(extra, list) or not all(isinstance(f, str) for f in extra):
        raise ValueError("releaseFiles must be an array of file names")
    names = {"plugin.json", main, *extra}
    names.update(name for name in ("README.md", "LICENSE") if (root / name).exists())
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        archive = Path(temp) / (tag + ".zip")
        unpacked = Path(temp) / "plugins"
        with ZipFile(archive, "w") as bundle:
            for name in sorted(names):
                bundle.writestr(ZipInfo(f"{slug}/{name}"), read(name))
        with ZipFile(archive) as bundle:
            bundle.extractall(unpacked)
        # Exercise production approval in staging. The operator owns the actual
        # approval list, so it must never be supplied by a plugin archive.
        (unpacked / "approved.json").write_text(
            json.dumps([{"slug": slug, "version": version}]), encoding="utf-8"
        )
        subprocess.run(
            ["node", str(HERE / "dist" / "check-package.js"), str(unpacked), slug],
            env={**os.environ, "NODE_ENV": "production"},
            check=True,
            timeout=30,
        )
        return archive.replace(output / archive.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("--source", type=Path, default=PLUGINS)
    parser.add_argument("--output", type=Path, default=Path("artifacts"))
    args = parser.parse_args()
    print(package(args.tag, args.source, args.output))
