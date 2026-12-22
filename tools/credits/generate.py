"""Generate the release credits from reviewed, version-specific metadata. Offline."""

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parents[2]
INDEX = "THIRD_PARTY_NOTICES.md"
METADATA = "tools/credits/upstream.tsv"
COMPOSE = ("docker-compose.yml", "infra/docker/docker-compose.observability.yml")


def normalize(name):
    return re.sub("[-_.]+", "-", name).lower()


def node_packages(root):
    """Read only the top-level pnpm 8 package keys. Reject other lock formats."""
    lock = (root / "pnpm-lock.yaml").read_text(encoding="utf-8")
    if not lock.startswith("lockfileVersion: '6.0'\n") or "\npackages:\n" not in lock:
        raise ValueError("Unsupported pnpm lockfile. Review the credits parser.")
    packages = set()
    for line in lock.split("\npackages:\n", 1)[1].splitlines():
        if not line.strip() or line.startswith("    "):
            continue
        m = re.fullmatch(r"  /((?:@[\w.-]+/)?[\w.-]+)@([\w.+-]+)(?:\(.+\))?:", line)
        if not m:
            raise ValueError(f"Unrecognized package entry {line!r}")
        packages.add(("npm", m[1], m[2]))

    # The direct section shows all locked versions of explicitly requested names.
    manifests = [root / "package.json"]
    for folder in ("core", "packages", "themes"):
        manifests.extend((root / folder).glob("*/package.json"))
    direct = set()
    for path in manifests:
        manifest = json.loads(path.read_bytes())
        for field in (
            "dependencies",
            "devDependencies",
            "optionalDependencies",
            "peerDependencies",
        ):
            direct.update(
                name
                for name, value in manifest.get(field, {}).items()
                if not value.startswith("workspace:")
            )
    missing = direct - {p[1] for p in packages}
    if missing:
        raise ValueError(f"Dependencies absent from the lockfile: {sorted(missing)}")
    return packages, direct


def python_packages(root):
    requirements = set()
    api = root / "core/api"
    manifests = [
        *api.glob("requirements*.txt"),
        *api.glob("scripts/*/requirements*.txt"),
        *(root / "tests").glob("*/requirements*.txt"),
    ]
    included = {path.resolve() for path in manifests}
    for path in manifests:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.partition("#")[0].strip()
            if not line:
                continue
            if (
                line.startswith("-r ")
                and (path.parent / line[3:]).resolve() in included
            ):
                continue
            match = re.fullmatch(
                r"([\w.-]+)(?:\[[\w,.-]+\])?((?:==|>=)[0-9.,<>a-z=]+)", line
            )
            if not match:
                raise ValueError(f"Review new requirement in {path.name}: {line}")
            requirements.add(("pypi", normalize(match[1]), match[2]))

    project = tomllib.loads((api / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]
    groups = [
        project.get("dependencies", []),
        *project.get("optional-dependencies", {}).values(),
    ]
    for group in groups:
        for spec in group:
            name = normalize(re.match(r"[\w.-]+", spec)[0])
            if not any(name == row[1] for row in requirements):
                raise ValueError(f"Add {name} to the installation requirements")
    return requirements


def services(root):
    result = set()
    for path in COMPOSE:
        for line in (root / path).read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("image:"):
                image = line.split(":", 1)[1].partition("#")[0].strip().strip("\"'")
                name, _, version = image.rpartition(":")
                result.add(("service", name, version))
    return result


def load_metadata(path, expected):
    data = {}
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t")
        if next(reader, []) != [
            "ecosystem",
            "name",
            "version",
            "license",
            "repository",
        ]:
            raise ValueError("Invalid credits header")
        for system, name, version, license_id, url in reader:
            key = (system, name, version)
            if key in data:
                raise ValueError(f"Duplicate credit: {key}")
            if not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+", url):
                raise ValueError(f"Invalid upstream URL for {name}")
            if not re.fullmatch(r"[\w.+() -]+", license_id) or license_id.upper() in {
                "UNKNOWN",
                "NOASSERTION",
                "UNLICENSED",
            }:
                raise ValueError(f"Review license for {name}")
            data[key] = (license_id, url)
    if data.keys() != expected:
        missing = sorted(expected - data.keys())
        stale = sorted(data.keys() - expected)
        raise ValueError(f"Update {METADATA}. Missing {missing}, obsolete {stale}.")
    return data


def table(title, keys, data):
    # Compact monorepos and duplicate versions, but never merge licenses.
    grouped = defaultdict(list)
    for key in sorted(keys):
        _, name, version = key
        grouped[data[key]].append(f"`{name}{'' if key[0] == 'pypi' else '@'}{version}`")
    rows = [
        f"## {title}",
        "",
        "| Source · Исходный код | License · Лицензия | Package · Пакет |",
        "| --- | --- | --- |",
    ]
    for (license_id, url), names in sorted(
        grouped.items(), key=lambda pair: pair[1][0].lower()
    ):
        repository = url.removeprefix("https://github.com/")
        rows.append(f"| [{repository}]({url}) | {license_id} | {', '.join(names)} |")
    return "\n".join(rows)


HEADER = """# Third-party notices · Сторонние компоненты

[English guide](docs/en/licensing.md) · [Руководство на русском](docs/ru/licensing.md) · [MDHAPS MIT](LICENSE)

<!-- prettier-ignore-start -->

The linked repositories identify upstream projects. Their authors retain their rights. This index covers locked npm packages including optional platforms, declared Python requirements and Compose services. Before redistributing bundled dependencies, include their actual licenses and notices and check the selected builds.

Ссылки ведут на исходные проекты. Права сохраняются за их авторами. Перечень охватывает npm-пакеты из файла фиксации зависимостей, включая варианты для других платформ, явные требования Python и сервисы Compose. При передаче сборки с зависимостями приложите их тексты лицензий и уведомлений, проверьте условия именно для выбранных сборок.

## Fonts and icons · Шрифты и значки

- [Inter](https://github.com/rsms/inter) · The Inter Project Authors · [Fontsource](https://github.com/fontsource/font-files) · [OFL-1.1](licenses/inter-OFL.txt)
- [Lucide](https://github.com/lucide-icons/lucide) · Lucide Icons and Contributors · [Feather](https://github.com/feathericons/feather) · Cole Bemis · [ISC and MIT](licenses/lucide-react.txt)

## Editor · Редактор

- [Tiptap](https://github.com/ueberdosis/tiptap/blob/4b8d4e9434cdaf624d1c982f3b99f95d1359b4e1/LICENSE.md) · Tiptap GmbH · [MIT](licenses/tiptap.txt)

## Runtime and tools · Среда и инструменты

[CPython](https://github.com/python/cpython) · [Node.js](https://github.com/nodejs/node) · [pnpm](https://github.com/pnpm/pnpm) · [pip](https://github.com/pypa/pip) · [PostgreSQL](https://github.com/postgres/postgres) · [SQLite](https://github.com/sqlite/sqlite) · [nginx](https://github.com/nginx/nginx) · [Docker Compose](https://github.com/docker/compose) · [Certbot](https://github.com/certbot/certbot) · [win-acme](https://github.com/win-acme/win-acme) · [NSSM](https://nssm.cc/) · [Gitleaks](https://github.com/gitleaks/gitleaks)

[Redis licensing by version · Условия Redis по версиям](https://redis.io/legal/licenses/). The Redis server and the Python client have separate licenses. Сервер Redis и клиент Python имеют собственные лицензии.

[Memurai Developer](https://docs.memurai.com/en/config-license) on Windows is only for development and testing. На Windows для Memurai Developer допустимы только разработка и тестирование.
"""

# Check the tracked text itself. A package upgrade also requires checking its notice.
ASSETS = {
    "@fontsource-variable/inter": (
        "5.3.2",
        "inter-OFL.txt",
        "3b0a5fca3d17942cde889069889dedbbbd075e9b599968c82a95f4d944e9b345",
    ),
    "lucide-react": (
        "1.77.0",
        "lucide-react.txt",
        "b495047bd93a9b06913511076f504daba17d5bbeb3e0650f3bb53a4220329c57",
    ),
    "@tiptap/core": (
        "2.27.2",
        "tiptap.txt",
        "c96e5ecb55ac593157ad1d21d1f44a611187f494a0f04c235a1ae692c88d6ba9",
    ),
}


def render(root):
    npm, direct_names = node_packages(root)
    python = python_packages(root)
    external = services(root)
    direct = {p for p in npm if p[1] in direct_names}
    for name, (version, filename, expected) in ASSETS.items():
        asset = (root / "licenses" / filename).read_text(encoding="utf-8")
        digest = hashlib.sha256(asset.encode("utf-8")).hexdigest()
        if digest != expected or {p[2] for p in npm if p[1] == name} != {version}:
            raise ValueError(f"Review upstream license text for {name}")
    data = load_metadata(root / METADATA, npm | python | external)
    return (
        "\n\n".join(
            [
                HEADER.strip(),
                table("Compose services · Сервисы Compose", external, data),
                table("Python requirements · Зависимости Python", python, data),
                table(
                    "Direct npm package names · Прямые зависимости npm", direct, data
                ),
                table(
                    "Other locked npm packages · Остальные зависимости npm",
                    npm - direct,
                    data,
                ),
                "<!-- prettier-ignore-end -->",
            ]
        )
        + "\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check", action="store_true", help="fail on stale or unreviewed credits"
    )
    mode.add_argument(
        "--bundle", type=Path, help="collect installed notices into a new directory"
    )
    args = parser.parse_args()
    path = ROOT / INDEX
    generated = render(ROOT)
    if args.check or args.bundle:
        if path.read_text(encoding="utf-8") != generated:
            raise ValueError(f"Run python tools/credits/generate.py and commit {INDEX}")
    else:
        path.write_text(generated, encoding="utf-8", newline="\n")
    if args.bundle:
        from bundle import collect

        packages = node_packages(ROOT)[0] | python_packages(ROOT) | services(ROOT)
        collect(ROOT, args.bundle, load_metadata(ROOT / METADATA, packages))
    print(f"Verified {INDEX} against the source manifests.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
