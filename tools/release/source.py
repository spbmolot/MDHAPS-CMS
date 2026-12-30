"""Build and verify portable source archives from the Git commit at HEAD."""

import argparse
import gzip
import hashlib
import io
import json
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROOT_FILES = {
    ".commitlintrc.json",
    ".eslintrc.json",
    ".gitignore",
    ".gitattributes",
    ".node-version",
    ".prettierignore",
    ".prettierrc.json",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "CONTRIBUTING.ru.md",
    "LICENSE",
    "README.md",
    "README.ru.md",
    "SECURITY.md",
    "SECURITY.ru.md",
    "THIRD_PARTY_NOTICES.md",
    "docker-compose.yml",
    "install.js",
    "package.json",
    "playwright.config.ts",
    "pnpm-lock.yaml",
    "pnpm-workspace.yaml",
    "start.js",
    "tsconfig.json",
    "turbo.json",
    "plugins/README.md",
}
SOURCE_DIRS = {
    ".changeset",
    ".github",
    ".husky",
    "core",
    "deploy",
    "docs",
    "examples",
    "infra",
    "licenses",
    "packages",
    "tests",
    "themes",
    "tools",
}
REQUIRED = {
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "README.md",
    "README.ru.md",
    ".node-version",
    "install.js",
    "start.js",
    "docker-compose.yml",
    "package.json",
    "pnpm-lock.yaml",
    "pnpm-workspace.yaml",
    "tsconfig.json",
    "turbo.json",
    "core/api/pyproject.toml",
    "core/api/app/__init__.py",
    "core/api/app/db/init_db.py",
    "core/api/app/main.py",
    "core/api/requirements.txt",
    "core/api/.env.example",
    "core/admin/package.json",
    "core/plugin-host/package.json",
    "themes/default/package.json",
    "themes/studio/package.json",
    "packages/sdk/package.json",
    "deploy/installers/local_source.py",
    "deploy/installers/local.py",
    "deploy/installers/studio.py",
    "deploy/installers/verify_theme.py",
    "examples/studio/content.json",
    "examples/studio/site.json",
    "examples/studio/translations.json",
    "examples/studio/translations.py",
    "themes/default/theme.json",
    "themes/studio/theme.json",
    "deploy/installers/install.sh",
    "deploy/installers/install.ps1",
    "deploy/installers/update.sh",
    "deploy/installers/update.ps1",
    "tools/docs.py",
    "tools/docs_site.cjs",
    "tools/manual.js",
    "tools/manual.css",
    "tools/reference.py",
    "tools/credits/generate.py",
    "tools/credits/upstream.tsv",
    "licenses/inter-OFL.txt",
    "licenses/lucide-react.txt",
    "licenses/tiptap.txt",
    "tools/release/source.py",
    "tools/release/manual.py",
    "docs/README.md",
    "docs/manual.json",
    *(
        f"docs/{lang}/{doc}.md"
        for lang in ("en", "ru")
        for doc in ("README", "installation", "licensing", "releases")
    ),
}
DENIED = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    ".next",
    ".turbo",
    ".pytest_cache",
    "backups",
    "__pycache__",
    "coverage",
    "test-results",
    "playwright-report",
    "e2e-data",
    ".npmrc",
    ".pypirc",
    ".netrc",
    "id_rsa",
    "id_ed25519",
    "dist",
    ".ruff_cache",
}
RUNTIME = ("core/api/content/", "core/content/", "core/api/backups/", "core/api/data/")
DENIED_SUFFIXES = (
    ".sqlite",
    ".sqlite3",
    ".db",
    ".db-wal",
    ".db-shm",
    ".dump",
    ".bak",
    ".log",
    ".err",
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".pyc",
    ".tsbuildinfo",
    ".tar",
    ".tar.gz",
    ".zip",
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def selected(name):
    """Export project sources. Never infer deliverables from the developer's worktree."""
    parts = name.split("/")
    if name not in ROOT_FILES and parts[0] not in SOURCE_DIRS:
        return False
    if (
        any(
            p in ("", ".", "..")
            or p.endswith((" ", "."))
            or p.casefold() in DENIED
            or (p.lower().startswith(".env") and p != ".env.example")
            or re.fullmatch(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", p, re.I)
            for p in parts
        )
        or re.search(r'[\\:*?"<>|\x00-\x1f]', name)
        or name.lower().startswith(RUNTIME)
        or name.lower().endswith(DENIED_SUFFIXES)
    ):
        raise ValueError(f"Refusing unsafe or non-source path in Git: {name!r}")
    return True


def git(repo, *args, data=None):
    result = subprocess.run(
        ["git", "-C", repo, *args], input=data, check=True, stdout=subprocess.PIPE
    )
    return result.stdout


def snapshot(repo):
    commit = git(repo, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    entries = {}
    seen = set()
    for record in git(repo, "ls-tree", "-rz", commit).split(b"\0"):
        if not record:
            continue
        metadata, path = record.split(b"\t", 1)
        mode, kind, oid = metadata.split()
        name = path.decode()
        if not selected(name):
            continue
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise ValueError(f"Linked files or submodules cannot be exported: {name}")
        if name.casefold() in seen:
            raise ValueError(f"Name collision on Windows: {name}")
        seen.add(name.casefold())
        entries[name] = (
            oid,
            0o755 if mode == b"100755" or name.endswith(".sh") else 0o644,
        )

    missing = REQUIRED - entries.keys()
    if missing:
        raise ValueError(
            f"Required release files absent from Git HEAD: {', '.join(sorted(missing))}"
        )
    # git cat-file supplies canonical Git bytes even on Windows with autocrlf enabled.
    data = b"".join(oid + b"\n" for oid, _ in entries.values())
    blobs = io.BytesIO(git(repo, "cat-file", "--batch", data=data))
    files = {}
    for name, (oid, mode) in entries.items():
        actual, kind, size = blobs.readline().split()
        content = blobs.read(int(size))
        if (
            oid != actual
            or kind != b"blob"
            or len(content) != int(size)
            or blobs.read(1) != b"\n"
        ):
            raise ValueError(f"Cannot read Git object for {name}")
        files[name] = (content, mode)
    return commit, files


def validate_versions(files, tag):
    def read(name):
        return files[name][0].decode("utf-8")

    manual = json.loads(read("docs/manual.json"))
    if (
        not {"en", "ru"}.issubset(manual["published"])
        or "README" not in manual["pages"]
    ):
        raise ValueError(
            "The English and Russian manuals must have a table of contents"
        )
    for lang in manual["published"]:
        for page in manual["pages"]:
            path = f"docs/{lang}/{page}.md"
            if (
                path not in files
                or not read(path).strip()
                or "<!-- translation pending -->" in read(path)
            ):
                raise ValueError(f"Missing or unfinished published chapter: {path}")

    package = json.loads(read("package.json"))
    version = package["version"]
    project = tomllib.loads(read("core/api/pyproject.toml"))["project"]
    api = re.search(
        r"""^__version__\s*=\s*["']([^"']+)["']""",
        read("core/api/app/__init__.py"),
        re.M,
    )
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}(?:-(?:beta|rc)\.[1-9][0-9]*)?", version):
        raise ValueError("Expected x.y.z, x.y.z-beta.N or x.y.z-rc.N")
    if project["version"] != version or not api or api[1] != version:
        raise ValueError("Root package and API versions must match")
    if tag is not None and tag != f"v{version}":
        raise ValueError(f"Expected release tag v{version}")
    if (
        "docs:build" not in package["scripts"]
        or "markdown-it" not in package["devDependencies"]
    ):
        raise ValueError("Missing offline manual build script or Markdown renderer")
    engines = package["engines"]
    node = read(".node-version").strip()
    if engines["node"] != f">={node} <{int(node.split('.')[0]) + 1}":
        raise ValueError("Inconsistent Node.js versions")
    if package["packageManager"] != f"pnpm@{engines['pnpm']}":
        raise ValueError("Inconsistent pnpm versions")
    for name in ("core/admin", "themes/default", "themes/studio"):
        deps = json.loads(read(f"{name}/package.json"))["dependencies"]
        for lib in ("next", "react", "react-dom"):
            if deps[lib] != package["pnpm"]["overrides"][lib]:
                raise ValueError(f"Inconsistent {lib} version in {name}")
    return version, node, engines["pnpm"]


def add_zip_member(archive, name, data, mode=0o644):
    info = zipfile.ZipInfo(name)
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | mode) << 16
    archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def archives(files, prefix):
    tar_buffer = io.BytesIO()
    zip_buffer = io.BytesIO()
    with (
        gzip.GzipFile(fileobj=tar_buffer, mode="wb", filename="", mtime=0) as gz,
        tarfile.open(mode="w", fileobj=gz, format=tarfile.PAX_FORMAT) as tar,
        zipfile.ZipFile(zip_buffer, mode="w") as zipped,
    ):
        for path, (data, mode) in files.items():
            name = f"{prefix}/{path}"
            member = tarfile.TarInfo(name)
            member.size = len(data)
            member.mode = mode
            tar.addfile(member, io.BytesIO(data))
            add_zip_member(zipped, name, data, mode)
    return {
        f"{prefix}.zip": zip_buffer.getvalue(),
        f"{prefix}.tar.gz": tar_buffer.getvalue(),
    }


def checksums(payload):
    return "".join(
        f"{sha256(data)}  {name}\n" for name, data in payload.items()
    ).encode()


def verify(output, prefix, files, manifest):
    """Compare archive members with the commit, without extracting or executing them."""
    names = [f"{prefix}.zip", f"{prefix}.tar.gz", "manifest.json"]
    paths = list(output.iterdir())
    if {p.name for p in paths} != {*names, "SHA256SUMS"} or any(
        p.is_symlink() or not p.is_file() for p in paths
    ):
        raise ValueError(f"Expected only the four release files in {output}")
    payload = {name: (output / name).read_bytes() for name in names}
    if (output / "SHA256SUMS").read_bytes() != checksums(payload):
        raise ValueError("SHA256SUMS mismatch")
    if manifest != payload["manifest.json"]:
        raise ValueError("Manifest does not match Git HEAD")

    with (
        zipfile.ZipFile(io.BytesIO(payload[names[0]])) as zipped,
        tarfile.open(mode="r:gz", fileobj=io.BytesIO(payload[names[1]])) as tar,
    ):
        expected = [f"{prefix}/{path}" for path in files]
        if tar.getnames() != expected or zipped.namelist() != expected:
            raise ValueError("Unexpected archive paths or order")
        for name, (data, mode) in zip(expected, files.values(), strict=True):
            member = tar.getmember(name)
            info = zipped.getinfo(name)
            if (
                not member.isfile()
                or member.size != len(data)
                or member.mode != mode
                or info.file_size != len(data)
                or (info.external_attr >> 16) != (stat.S_IFREG | mode)
                or tar.extractfile(member).read() != data
                or zipped.read(info) != data
            ):
                raise ValueError(f"Source or permissions differ from Git HEAD: {name}")


def release(repo, output, tag=None, *, build=False):
    commit, files = snapshot(repo)
    version, node, pnpm = validate_versions(files, tag)
    prefix = f"mdhaps-{version}"
    manifest = (
        json.dumps(
            {
                "commit": commit,
                "version": version,
                "node": node,
                "pnpm": pnpm,
                "files": {
                    path: {"sha256": sha256(data), "mode": oct(mode), "size": len(data)}
                    for path, (data, mode) in files.items()
                },
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode()
    if build:
        output.mkdir(parents=True, exist_ok=True)
        if any(output.iterdir()):
            raise ValueError(f"Choose an empty --output directory instead of {output}")
        with tempfile.TemporaryDirectory(dir=output) as temp:
            stage = Path(temp)
            payload = archives(files, prefix)
            payload["manifest.json"] = manifest
            payload["SHA256SUMS"] = checksums(payload)
            for name, data in payload.items():
                (stage / name).write_bytes(data)
            verify(stage, prefix, files, manifest)
            for name in payload:
                (stage / name).rename(output / name)
    else:
        verify(output, prefix, files, manifest)
    return f"Verified {prefix} at {commit} ({len(files)} files) in {output}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "verify"))
    parser.add_argument("--output", type=Path, default=ROOT / "dist/release")
    parser.add_argument(
        "--tag", help="Check that the commit declares this exact vX.Y.Z tag"
    )
    args = parser.parse_args()
    try:
        print(release(ROOT, args.output, args.tag, build=args.action == "build"))
    except (
        OSError,
        KeyError,
        TypeError,
        ValueError,
        tarfile.TarError,
        zipfile.BadZipFile,
        subprocess.CalledProcessError,
    ) as exc:
        sys.exit(f"Release validation failed: {exc}")
