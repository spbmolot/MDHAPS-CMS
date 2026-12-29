"""Local, isolated MDHAPS installations. Only trusted release files are executable.

The fleet root, release directory, local keys and process launcher belong to the
operator. No credentials, file names, commands, ports or URLs come from the API.
"""
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import sqlite3
import ssl
import subprocess
import sys
import tempfile
from collections.abc import Callable
from contextlib import ExitStack, closing
from datetime import UTC, datetime
from pathlib import Path

import httpx
from cryptography import x509
from cryptography.exceptions import UnsupportedAlgorithm
from fastapi import HTTPException

from app.services import fleet_storage
from app.services.extension_contract import validate_requirements
from app.services.fleet_storage import FleetError as FleetError
from app.services.fleet_storage import Prepared as Prepared
from app.services.fleet_storage import _safe as _safe

SOURCE = Path(__file__).resolve().parents[4]
TEMPLATES = ("default", "studio")
THEME_PACKAGES = frozenset(f"themes/{name}/package.json" for name in TEMPLATES)
SERVICES = ("api", "theme", "admin", "plugins")
PLUGIN_NAMES = ("reading-time", "seo")
HOST_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
CODE_TYPES = {
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".json",
    ".css",
    ".scss",
    ".svg",
    ".png",
    ".woff",
    ".woff2",
    ".ico",
    ".jpg",
    ".webp",
    ".py",
    ".ini",
    ".mako",
    ".toml",
    ".sh",
    ".ps1",
    ".md",
    ".yaml",
    ".txt",
    ".html",
    ".d.ts",
    ".gitattributes",
}


def _path(root: Path, slug: str) -> Path:
    if not re.fullmatch(HOST_LABEL, slug) or re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", slug):
        raise FleetError("invalid_site")
    return _safe(_safe(root / "sites") / slug)


def _write(path: Path, value: dict | str):
    _safe(path)
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, indent=2)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as fp:
        fp.write(value + "\n")
    Path(fp.name).replace(path)


def _read(path: Path) -> dict:
    return json.loads(_safe(path).read_text("utf-8"))


def _ports(root: Path) -> dict[str, int]:
    # Reserve the sockets together. Avoid reusing inactive sibling ports too.
    used = set()
    for path in (root / "sites").glob("*/instance.json"):
        used.update(_read(path)["ports"].values())
    ports = {}
    with ExitStack() as stack:
        for name in SERVICES:
            while True:
                sock = stack.enter_context(socket.socket())
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
                if port not in used:
                    ports[name] = port
                    break
    return ports


def _release(component: str, template: str) -> dict[str, Path]:
    # Reuse the installer's source exclusions. Also restrict the copied tree
    # to application directories, not runtime data or local credential files.
    import runpy

    release = Path(os.getenv("FLEET_RELEASE_DIR") or SOURCE).resolve(strict=True)
    files = runpy.run_path(str(SOURCE / "deploy/installers/local_source.py"))["files"](release)
    selected = {}
    for key, file in files.items():
        if key.startswith("examples/plugins/"):
            target = key.removeprefix("examples/")
            if component in ("all", "plugins") and any(
                target.startswith(f"plugins/{p}/") for p in PLUGIN_NAMES
            ):
                if file.name in {"plugin.json", "index.js", "index.py", "README.md"}:
                    selected[target] = file
            continue
        if "/" not in key:
            if component in ("all", "cms"):
                selected[key] = file
            continue
        if file.name.startswith(".env"):
            continue
        # The API serves this single WordPress plugin as a download.
        if file.suffix.lower() not in CODE_TYPES and key != "core/api/app/api/mdhaps-ownership.php":
            continue
        if file.suffix.lower() in {".ini", ".toml", ".yaml", ".json", ".txt"} and not (
            file.name
            in {
                "theme.json",
                ".eslintrc.json",
                "package.json",
                "tsconfig.json",
                "tsconfig.build.json",
                "alembic.ini",
                "pyproject.toml",
                "requirements.txt",
                "requirements-dev.txt",
            }
            or key
            in {
                "examples/studio/content.json",
                "examples/studio/site.json",
                "examples/studio/translations.json",
            }
            or key.startswith("core/api/scripts/pilot/")
        ):
            continue
        if key.startswith("themes/"):
            # pnpm checks all workspace manifests, including the inactive theme,
            # against the lockfile installed by the CMS update.
            if (
                component == "all"
                or (component == "cms" and key in THEME_PACKAGES)
                or (component == "theme" and key.startswith(f"themes/{template}/"))
            ):
                selected[key] = file
        elif component in ("all", "cms") and (
            key.startswith(
                (
                    "core/admin/app/",
                    "core/admin/components/",
                    "core/admin/lib/",
                    "core/api/app/",
                    "core/api/alembic/",
                    "core/api/scripts/",
                    "core/plugin-host/src/",
                    "deploy/installers/",
                    "packages/",
                    "examples/studio/",
                )
            )
            or re.fullmatch(r"core/(admin|api|plugin-host)/[^/]+", key)
        ):
            selected[key] = file
    if not selected:
        raise FleetError("update_failed")
    return selected


def _env() -> dict[str, str]:
    # A controller may itself be a running installation. A fresh process must
    # never inherit its database, API secrets, webhooks or Python search path.
    env = {
        key: os.environ[key]
        for key in (
            "PATH",
            "SystemRoot",
            "SYSTEMROOT",
            "WINDIR",
            "TEMP",
            "TMP",
            "TMPDIR",
            "USERPROFILE",
            "HOME",
            "LOCALAPPDATA",
            "APPDATA",
            "PATHEXT",
            "COMSPEC",
            "LANG",
        )
        if key in os.environ
    }
    env.update(PYTHONIOENCODING="utf-8", NO_PROXY="localhost,127.0.0.1", FLEET_DIR="")
    return env


def _run(script: Path, path: Path, *args: str, payload: dict | None = None):
    subprocess.run(
        [sys.executable, "-I", "-X", "utf8", "-B", str(script), *args],
        cwd=path / "core/api",
        env=_env(),
        timeout=180,
        check=True,
        input=json.dumps(payload).encode() if payload else b"",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _credentials(root: Path, slug: str) -> Path:
    private = _safe(root / "private")
    return _safe(private / f"{slug}.json")


def _local(slug: str, port: int):
    return f"http://{slug}.localhost:{port}"


def _site_env(path: Path, ports: dict[str, int]) -> str:
    theme = _local(path.name, ports["theme"])
    admin = _local(path.name, ports["admin"])
    # Paths in settings default to this site, based on the API's __file__.
    return "\n".join(
        f"{key}={json.dumps(value)}"
        for key, value in {
            "ENVIRONMENT": "development",
            "SECRET_KEY": secrets.token_hex(32),
            "JWT_SECRET_KEY": secrets.token_hex(32),
            "DATABASE_URL": "sqlite+aiosqlite:///../../data/site.db",
            "REDIS_URL": "redis://127.0.0.1:9/0?socket_connect_timeout=0.1",
            "SEARCH_ENABLED": "false",
            "MEILISEARCH_URL": "http://127.0.0.1:9",
            "PLUGIN_HOST_SECRET": secrets.token_hex(32),
            "REVALIDATE_SECRET": secrets.token_hex(32),
            "ADMIN_ORIGINS": admin,
            "APPEARANCE_ORIGINS": f"{theme},{admin}",
            "CORS_ORIGINS": f"{theme},{admin}",
        }.items()
    )


def _check_extensions(path: Path, template: str, component: str, files: dict[str, Path]) -> None:
    """Use the target site's resulting packages, never the controller's versions."""
    def version(key: str) -> str:
        # A missing package cannot satisfy a declared version requirement.
        source = files.get(key) if component in ("all", "cms") else _safe(path / key)
        if source is not None and source.is_file():
            package = _read(source)
            value = package.get("version") if isinstance(package, dict) else None
            if isinstance(value, str):
                return value
        return ""

    cms = version("package.json")
    api = cms
    if component != "all" and (path / "core/api/.env").is_file():
        api = fleet_storage._settings(path).get("API_VERSION") or cms
    base = {"cms": cms, "api": api}
    try:
        if component != "plugins":
            versions = {**base, "sdk": version("packages/sdk/package.json")}
            key = f"themes/{template}/theme.json"
            theme = path / key if component == "cms" else files[key]
            validate_requirements("theme", _read(theme), versions)
        if component != "theme":
            versions = {**base, "pluginApi": version("packages/plugin-api/package.json")}
            for slug in PLUGIN_NAMES:
                key = f"plugins/{slug}/plugin.json"
                if component == "cms" and not _safe(path / key).is_file():
                    continue  # Older sites may have no plugins.
                plugin = path / key if component == "cms" else files[key]
                validate_requirements("plugin", _read(plugin), versions)
    except HTTPException as exc:
        raise FleetError("extension_incompatible") from exc


def _create(root: Path, path: Path, name: str, template: str, provision_id: str | None):
    private = _credentials(root, path.name)
    # A retry may finish only the same, previously authorised creation. Never
    # adopt an arbitrary existing directory or replace its credentials.
    if provision_id is not None and not re.fullmatch(r"[a-f0-9]{32}", provision_id):
        raise FleetError("invalid_site")
    if path.exists():
        if provision_id and (path / "instance.json").is_file():
            info = _read(path / "instance.json")
            if info.get("provision_id") == provision_id:
                return info
        raise FleetError("invalid_site")
    if private.exists() and (
        not provision_id or _read(private).get("provision_id") != provision_id
    ):
        raise FleetError("invalid_site")
    files = _release("all", template)
    _check_extensions(path, template, "all", files)
    private.parent.mkdir(mode=0o700, exist_ok=True)
    path.parent.mkdir(mode=0o700, exist_ok=True)
    ports = _ports(root)
    account = {"email": "admin@example.com", "password": secrets.token_urlsafe(28)}
    # Build inside a staging directory on the same volume. A failed import
    # cannot leave an apparently healthy site or overwrite another install.
    with tempfile.TemporaryDirectory(dir=path.parent) as work:
        stage = Path(work) / "site"
        for folder in ("data", "config", "content/uploads", "backups", "tls"):
            (stage / folder).mkdir(mode=0o700, parents=True)
        for key, src in files.items():
            dst = stage / key
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
        _write(stage / "core/api/.env", _site_env(path, ports))
        _write(
            stage / "instance.json",
            {
                "id": path.name,
                "template": template,
                "ports": ports,
                "managed": sorted(files),
                "theme_packages": _theme_hashes(files),
                "restart_required": False,
                "provision_id": provision_id,
            },
        )
        _run(
            stage / "core/api/scripts/fleet_seed.py",
            stage,
            payload={**account, "name": name, "template": template},
        )
        _write(private, {**account, "provision_id": provision_id})
        try:
            stage.rename(path)
        except OSError:
            private.unlink()
            raise
    return _read(path / "instance.json")


def backups(root: Path, site_id: str) -> list[dict]:
    directory = _safe(_path(root.resolve(), site_id) / "backups")
    rows = []
    for path in sorted(directory.glob("mdhaps-*.tar.gz"), reverse=True):
        if not re.fullmatch(r"mdhaps-\d{8}-\d{6}-\d{3}(?:-[\w-]+)?\.tar\.gz", path.name):
            continue
        stat = _safe(path).stat()
        rows.append(
            {
                "name": path.name,
                "size": stat.st_size,
                "created_at": datetime.fromtimestamp(stat.st_mtime, UTC).isoformat(),
            }
        )
    return rows


def database(root: Path, site_id: str) -> str:
    """Only expose supported and isolated storage types."""
    try:
        storage = fleet_storage.inspect(_path(root.resolve(), site_id))
        if storage.kind == "postgresql" and not all(
            shutil.which(tool) for tool in ("pg_dump", "pg_restore")
        ):
            return "unknown"
        return storage.kind
    except (FleetError, OSError, ValueError):
        return "unknown"


def _backup(path: Path, label: str) -> Prepared:
    storage = fleet_storage.inspect(path)
    installation = fleet_storage.installation(path)
    submissions = fleet_storage.submissions(storage)
    folder = path / "backups"
    pattern = f"mdhaps-*-{label}.tar.gz"
    previous = set(folder.glob(pattern))
    tool = SOURCE / "core/api/scripts/backup.py"
    try:
        _run(tool, path, "--site-dir", str(path), "create", "--label", label)
    except (OSError, subprocess.SubprocessError):
        raise FleetError("backup_failed") from None
    # Isolate this invocation from backups with older names and clock skew.
    created = set(folder.glob(pattern)) - previous
    if len(created) != 1:
        raise FleetError("backup_invalid")
    archive = created.pop()
    try:
        proof = Prepared(
            archive, fleet_storage.digest(archive), storage.kind, submissions, installation
        )
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            archived_env = Path(temp) / "api.env"
            _run(
                tool,
                path,
                "--site-dir",
                str(path),
                "verify",
                str(archive),
                "--match-release",
                "--extract-env",
                str(archived_env),
            )
            if fleet_storage.digest(archived_env) != fleet_storage.digest(path / "core/api/.env"):
                raise FleetError("backup_invalid")
    except (OSError, subprocess.SubprocessError):
        raise FleetError("backup_invalid") from None
    fleet_storage.check_files(storage, proof)
    return proof


def prepare(root: Path, site: dict) -> Prepared:
    """Create one verified local backup. Caller holds the Fleet site lock."""
    path = _path(root.resolve(), site["id"])
    try:
        info = _read(path / "instance.json")
        if info["id"] != path.name or info["template"] != site["template"]:
            raise FleetError("invalid_site")
        proof = _backup(path, "before-update")
        if not isinstance(proof, Prepared):
            raise FleetError("backup_invalid")
        verify(root, site, proof)
        return proof
    except (OSError, KeyError, ValueError):
        raise FleetError("backup_failed") from None


def verify(root: Path, site: dict, prepared: Prepared) -> None:
    """Fail closed if anything changed during the off-host recovery drill."""
    try:
        path = _path(root.resolve(), site["id"])
        fleet_storage.submissions(fleet_storage.inspect(path), prepared)
    except (OSError, KeyError, ValueError):
        raise FleetError("site_changed") from None


def _automatic() -> bool:
    mode = os.getenv("FLEET_TLS_MODE", "manual")
    if mode not in {"manual", "automatic"}:
        raise FleetError("certificate_failed")
    return mode == "automatic"


def _certificate(path: Path, domain: str | None) -> dict:
    if not domain:
        return {"status": "none", "expires_at": None}
    chain = _safe(path / "tls/fullchain.pem")
    if not chain.exists():
        return {"status": "pending", "expires_at": None}
    try:
        cert = x509.load_pem_x509_certificate(chain.read_bytes())
        names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        hosts = {s.lower() for s in names.get_values_for_type(x509.DNSName)}
        now = datetime.now(UTC)
        state = "valid"
        if domain not in hosts and "*." + domain.split(".", 1)[1] not in hosts:
            state = "error"
        elif cert.not_valid_after_utc <= now:
            state = "expired"
        elif cert.not_valid_before_utc > now:
            state = "error"
        elif not _automatic():
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(chain, _safe(path / "tls/privkey.pem"), password="")
        return {"status": state, "expires_at": cert.not_valid_after_utc.isoformat()}
    except (
        ValueError,
        OSError,
        UnsupportedAlgorithm,
        x509.ExtensionNotFound,
        x509.DuplicateExtension,
        x509.UnsupportedGeneralNameType,
    ):
        return {"status": "error", "expires_at": None}


def _domain(path: Path, domain: str | None, ports: dict[str, int]):
    # An operator imports this fragment into Caddy only after building the
    # admin with /admin and provisioning keys. No DNS or ACME requests here.
    fragment = _safe(path / "Caddyfile")
    if not domain:
        fragment.unlink(missing_ok=True)
        return
    base = (path / "tls").as_posix()
    if any(c in base for c in '\r\n"{}'):
        raise FleetError("domain_failed")
    tls = "" if _automatic() else f'    tls "{base}/fullchain.pem" "{base}/privkey.pem"'
    _write(
        fragment,
        f"""https://{domain} {{
{tls}
    @admin path /admin /admin/*
    handle @admin {{
        reverse_proxy 127.0.0.1:{ports["admin"]}
    }}
    @api path /api/* /uploads/*
    handle @api {{
        reverse_proxy 127.0.0.1:{ports["api"]}
    }}
    handle {{
        reverse_proxy 127.0.0.1:{ports["theme"]}
    }}
}}""",
    )


def _health(ports: dict) -> str | tuple[str, str | None]:
    # Do not follow redirects and never make a request to the entered domain.
    with httpx.Client(trust_env=False, timeout=2) as client:
        try:
            result = client.get(f"http://127.0.0.1:{ports['api']}/api/health/editorial")
        except httpx.HTTPError:
            return "offline"
        try:
            payload = result.json()
            if not result.is_success or payload.get("status") != "ready":
                return "degraded"
            for key, route in (("theme", "/"), ("admin", "/login"), ("plugins", "/health")):
                response = client.get(f"http://127.0.0.1:{ports[key]}{route}")
                if key == "admin" and response.status_code == 404:
                    response = client.get(f"http://127.0.0.1:{ports[key]}/admin/login")
                if not 200 <= response.status_code < 400:
                    return "degraded"
        except (httpx.HTTPError, ValueError, AttributeError):
            return "degraded"
        version = payload.get("version")
        if not isinstance(version, str) or not re.fullmatch(
            r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]{1,40})?", version
        ):
            version = None
        return "ready", version


def _snapshot(root: Path, path: Path, info: dict, domain: str | None) -> dict:
    ports = info["ports"]
    archives = backups(root, path.name)
    certificate = _certificate(path, domain)
    theme = info["template"]
    public = certificate["status"] == "valid"
    result = _health(ports)
    health, runtime_version = result if isinstance(result, tuple) else (result, None)
    return {
        "health": health,
        "runtime_version": runtime_version,
        "database": database(root, path.name),
        "url": f"https://{domain}" if public else _local(path.name, ports["theme"]),
        "admin_url": f"https://{domain}/admin" if public else _local(path.name, ports["admin"]),
        "cms_version": _read(path / "package.json")["version"],
        "theme_version": _read(path / f"themes/{theme}/theme.json")["version"],
        "plugins_version": ", ".join(
            f"{p} {_read(path / 'plugins' / p / 'plugin.json')['version']}" for p in PLUGIN_NAMES
        ),
        "last_backup_at": archives[0]["created_at"] if archives else None,
        "backup_count": len(archives),
        "certificate": certificate,
        "restart_required": info["restart_required"],
        "message": "restart_required" if info["restart_required"] else health,
    }


def execute(
    root: Path,
    site: dict,
    action: str,
    *,
    prepared: Prepared | None = None,
    release: dict[str, Path] | None = None,
) -> dict:
    root = root.resolve()
    path = _path(root, site["id"])
    template = site["template"]
    domain = site.get("domain")
    if template not in TEMPLATES or path.name == "fleet" or not site["name"].strip():
        raise FleetError("invalid_site")
    if domain and (
        len(domain) > 253 or not re.fullmatch(rf"{HOST_LABEL}(?:\.{HOST_LABEL})+", domain)
    ):
        raise FleetError("domain_failed")
    if domain:
        _automatic()  # Validate the operator setting before persisting a new site.
    try:
        if action == "create":
            info = _create(root, path, site["name"], template, site.get("provision_id"))
        else:
            if not (path / "instance.json").is_file():
                raise FleetError("not_installed")
            info = _read(path / "instance.json")
        if (
            info["id"] != path.name
            or info["template"] != template
            or any(
                not isinstance(info["ports"][k], int) or not 1024 <= info["ports"][k] <= 65535
                for k in SERVICES
            )
        ):
            raise FleetError("invalid_site")
        if action in ("domain", "create", "certificate"):
            _domain(path, domain, info["ports"])
        elif action == "backup":
            _backup(path, "manual")
        elif action in ("update_cms", "update_theme", "update_plugins"):
            component = action.removeprefix("update_")
            if prepared is not None:
                verify(root, site, prepared)
            if release is None:
                release = _release(component, template)
            _check_extensions(path, template, component, release)
            if prepared is None:
                prepared = prepare(root, site)
            _update(path, info, component, prepared, release)
        elif action != "check":
            raise FleetError("invalid_site")
        return _snapshot(root, path, info, domain)
    except FleetError:
        raise
    except (OSError, KeyError, ValueError, subprocess.SubprocessError, TypeError, sqlite3.Error):
        code = {
            "create": "provision",
            "check": "check",
            "domain": "domain",
            "backup": "backup",
            "certificate": "certificate",
        }.get(action, "update")
        raise FleetError(f"{code}_failed") from None


def _belongs(key: str, component: str, template: str) -> bool:
    if component == "theme":
        return key.startswith(f"themes/{template}/")
    if component == "plugins":
        return any(key.startswith(f"plugins/{plugin}/") for plugin in PLUGIN_NAMES)
    return (
        key in THEME_PACKAGES
        or key.startswith(("core/", "packages/", "examples/", "deploy/"))
        or "/" not in key
    )


def _theme_hashes(files: dict[str, Path]) -> dict[str, str]:
    return {
        key: hashlib.sha256(files[key].read_bytes()).hexdigest()
        for key in THEME_PACKAGES & files.keys()
    }


def _check_theme_packages(path: Path, info: dict, files: dict[str, Path], component: str):
    # A component update must never remove an existing workspace manifest.
    required = {f"themes/{info['template']}/package.json"}
    if component == "cms":
        required.update(THEME_PACKAGES.intersection(info["managed"]))
    if not required <= files.keys():
        raise FleetError("update_failed")
    for key in THEME_PACKAGES & files.keys():
        installed = _safe(path / key)
        candidate = _read(files[key])
        if not candidate.get("name"):
            raise FleetError("update_failed")
        if not installed.exists() and component == "cms":
            continue
        current = _read(installed)
        # Legacy installations predate fingerprints. Still refuse a different workspace.
        digest = info.get("theme_packages", {}).get(key)
        if current.get("name") != candidate["name"] or (
            digest and hashlib.sha256(installed.read_bytes()).hexdigest() != digest
        ):
            raise FleetError("update_failed")
        # A theme cannot independently change requirements owned by the CMS lockfile.
        if component == "theme" and any(
            current.get(section, {}) != candidate.get(section, {})
            for section in (
                "dependencies",
                "devDependencies",
                "peerDependencies",
                "optionalDependencies",
            )
        ):
            raise FleetError("update_failed")


def _offline(path: Path, ports: dict) -> None:
    # Upgrade a private SQLite snapshot before switching anything. Schema
    # updates require a stopped installation, so no writes can be lost.
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", ports["api"])) == 0:
            raise FleetError("update_failed")
    source = path / "data/site.db"
    if any(Path(str(source) + suffix).exists() for suffix in ("-wal", "-journal")):
        raise FleetError("update_failed")


def _migrate(path: Path, stage: Path, ports: dict) -> str:
    _offline(path, ports)
    source = path / "data/site.db"
    fingerprint = fleet_storage.digest(source)
    database = stage / "data/site.db"
    database.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(source)) as original, closing(sqlite3.connect(database)) as copy:
        original.backup(copy)
    _run(
        stage / "core/api/app/db/init_db.py",
        stage,
        "--database-url",
        "sqlite+aiosqlite:///../../data/site.db",
    )
    return fingerprint


def _update(
    path: Path,
    info: dict,
    component: str,
    prepared: Prepared | None = None,
    release: dict[str, Path] | None = None,
):
    template = info["template"]
    files = _release(component, template) if release is None else release
    if not files:
        raise FleetError("update_failed")
    previous = {k for k in info["managed"] if _belongs(k, component, template)}
    remove = previous - files.keys()
    for key in previous | files.keys():
        target = _safe(path / key)
        if (
            not _belongs(key, component, template)
            or not target.is_relative_to(path)
            or ".." in Path(key).parts
            or key != target.relative_to(path).as_posix()
            or target.name.startswith(".env")
            or key.startswith(("core/api/content/", "core/api/.venv/"))
            or key in {"instance.json", "Caddyfile"}
        ):
            raise FleetError("invalid_site")
        if target.exists() and key not in previous:
            # An operator may have put a custom file at a new release path.
            raise FleetError("update_failed")
    if component == "plugins":
        for slug in PLUGIN_NAMES:
            manifest = _read(files[f"plugins/{slug}/plugin.json"])
            if not manifest.get("version") or manifest.get("slug") != slug:
                raise FleetError("update_failed")
    elif component == "theme":
        if not _read(files[f"themes/{template}/theme.json"]).get("version"):
            raise FleetError("update_failed")
    elif not _read(files["package.json"]).get("version"):
        raise FleetError("update_failed")
    if component in ("cms", "theme"):
        _check_theme_packages(path, info, files, component)

    if prepared is None:
        prepared = _backup(path, "before-update")
    with tempfile.TemporaryDirectory(dir=path) as temp:
        staging, rollback = Path(temp) / "new", Path(temp) / "old"
        changed = set(remove)
        for key, src in files.items():
            target = path / key
            if not target.is_file() or src.read_bytes() != target.read_bytes():
                changed.add(key)
        if not changed:
            return
        migration = any(k.startswith("core/api/alembic/") for k in changed)
        for key, src in files.items():
            if key in changed or migration:
                (staging / key).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, staging / key)
        fingerprint = None
        if migration:
            if prepared.database != "sqlite":
                # Updating a live PostgreSQL schema is an operator maintenance operation.
                # Never call pg_restore on a client's database as automatic rollback.
                raise FleetError("postgres_migration_required")
            fingerprint = _migrate(path, staging, info["ports"])

        def switch(release_file: Callable[[], None]) -> None:
            applied = []
            try:
                # All reversible file changes precede any database switch. Automatic
                # compensation only restores program files, never client submissions.
                for key in sorted(changed):
                    target, old = path / key, rollback / key
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if target.exists():
                        old.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(target, old)
                    if key in remove:
                        target.unlink(missing_ok=True)
                    else:
                        (staging / key).replace(target)
                    applied.append(key)
                updated = {
                    **info,
                    "managed": sorted((set(info["managed"]) - remove) | files.keys()),
                    "theme_packages": {**info.get("theme_packages", {}), **_theme_hashes(files)},
                    "restart_required": True,
                    "generation": secrets.token_hex(12),
                }
                rollback.mkdir(exist_ok=True)
                shutil.copy2(path / "instance.json", rollback / "instance.json")
                _write(path / "instance.json", updated)
                applied.append("instance.json")
                if fingerprint is not None:
                    _offline(path, info["ports"])
                    database = path / "data/site.db"
                    stamp = database.stat()
                    if fleet_storage.digest(database) != fingerprint:
                        raise FleetError("site_changed")
                    if os.name == "nt":
                        # Windows prohibits replacing an open sqlite3 handle. Verify
                        # under the writer lock, then close it only for the rename.
                        release_file()
                    latest = database.stat()
                    if (latest.st_ino, latest.st_size, latest.st_mtime_ns) != (
                        stamp.st_ino,
                        stamp.st_size,
                        stamp.st_mtime_ns,
                    ):
                        raise FleetError("site_changed")
                    (staging / "data/site.db").replace(database)
                info.update(updated)
            except Exception:
                for key in reversed(applied):
                    if (rollback / key).exists():
                        (rollback / key).replace(path / key)
                    else:
                        (path / key).unlink(missing_ok=True)
                raise

        if prepared is not None:
            fleet_storage.submissions(fleet_storage.inspect(path), prepared, switch)
        else:
            switch(lambda: None)
