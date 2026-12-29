"""Build a portable theme pilot kit after pnpm --filter create-cms-theme build."""

import json
import posixpath
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "packages" / "create-cms-theme"


def pack():
    version = json.loads((PACKAGE / "package.json").read_text(encoding="utf8"))[
        "version"
    ]
    release = ROOT / "dist" / f"mdhaps-{version}-theme-pilot.zip"
    release.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="mdhaps-kit-") as tmp:
        base = Path(tmp)
        kit = base / "kit"
        samples = kit / "samples"
        samples.mkdir(parents=True)
        pnpm = shutil.which("pnpm")
        if not pnpm:
            raise RuntimeError("pnpm is required")
        subprocess.run(
            [pnpm, "pack", "--pack-destination", kit.as_posix()],
            cwd=PACKAGE,
            check=True,
        )
        package = f"create-cms-theme-{version}.tgz"
        if not (kit / package).is_file():
            raise RuntimeError("Missing generator archive")
        manifest = {
            "name": "mdhaps-pilot",
            "private": True,
            "packageManager": "pnpm@8.15.0",
            "dependencies": {"create-cms-theme": "file:./" + package},
        }
        (kit / "package.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf8"
        )
        shutil.copyfile(Path(__file__).with_name("README.md"), kit / "README.md")
        shutil.copyfile(ROOT / "LICENSE", kit / "LICENSE")
        shutil.copyfile(ROOT / "THIRD_PARTY_NOTICES.md", kit / "THIRD_PARTY_NOTICES.md")
        for lang in sorted((ROOT / "docs").iterdir()):
            if not (lang / "themes.md").is_file():
                continue
            dest = kit / "docs" / lang.name
            dest.mkdir(parents=True)
            for page in lang.glob("*.md"):
                shutil.copyfile(page, dest / page.name)
        # Keep relative manual links working, including licences and examples.
        # Workflow files are references only and stay outside .github in the kit.
        references = {
            path.relative_to(ROOT).as_posix()
            for pattern in (
                ".github/workflows/*.yml",
                "licenses/*.txt",
                "core/api/scripts/pilot/corpora/*.json",
                "deploy/operations/mdhaps-monitor.xml",
                "deploy/operations/monitor.example.json",
                "tests/load/test_metrics.py",
            )
            for path in ROOT.glob(pattern)
            if path.is_file() and not path.is_symlink()
        }
        for page in kit.rglob("*.md"):
            source = page.read_text(encoding="utf8")
            for url in re.findall(r"\]\(([^\s\)#]+)", source):
                if ":" in url:
                    continue
                ref = posixpath.normpath(
                    posixpath.join(page.parent.relative_to(kit).as_posix(), url)
                )
                if ref.startswith("../") or ref.startswith("/") or "\\" in ref:
                    raise ValueError(ref)
                if (kit / ref).is_file():
                    continue
                if ref not in references:
                    raise ValueError("Unresolved reference in kit: " + ref)
                target = ref.replace(".github/workflows/", "references/workflows/")
                if target != ref:
                    source = source.replace(
                        "](" + url,
                        "]("
                        + url.replace(".github/workflows/", "references/workflows/"),
                    )
                (kit / target).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / ref, kit / target)
            page.write_text(source, encoding="utf8", newline="\n")
        for starter in ("agency", "journal", "catalog"):
            subprocess.run(
                [
                    "node",
                    str(PACKAGE / "dist" / "index.js"),
                    "--defaults",
                    starter + "-demo",
                    "--starter",
                    starter,
                ],
                cwd=samples,
                check=True,
            )
        archive = base / "pilot.zip"
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as out:
            for path in sorted(kit.rglob("*")):
                if path.is_file():
                    if path.name.startswith(".") and path.name not in (
                        ".gitignore",
                        ".env.example",
                    ):
                        raise ValueError("Unexpected hidden file in kit")
                    out.write(path, path.relative_to(kit).as_posix())
        with ZipFile(archive) as check:
            if check.testzip():
                raise ValueError("Corrupt pilot archive")
        shutil.copyfile(archive, release)
    print(release)


if __name__ == "__main__":
    pack()
