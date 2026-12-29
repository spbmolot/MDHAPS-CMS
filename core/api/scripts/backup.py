"""Back up and restore an MDHAPS site.

A backup is one file, <BACKUPS_DIR>/mdhaps-<UTC date>-<time>-<ms>[-label].tar.gz, with:
- the database: SQLite through the online backup API, PostgreSQL through
  pg_dump (custom format; prefer the PostgreSQL client of the server's version);
- UPLOADS_DIR, CONFIG_DIR and local plugins (default <repo>/plugins);
- core/api/.env as api.env (secrets: the file is readable by its owner only).

Restore puts back the database, uploads, config and bundled plugins, and rebases
local media paths on UPLOADS_DIR. The current .env is kept;
the one in the backup is there for moving to a new server. Before restoring,
a "pre-restore" backup of the current state is made. Stop the API first when
restoring PostgreSQL, so pg_restore can drop the tables.

Usage (from core/api, with the same .env the API uses):
    python scripts/backup.py [--dir PATH] [--plugins-dir PATH] create [--keep 10] [--label NAME]
    python scripts/backup.py [--dir PATH] list
    python scripts/backup.py [--dir PATH] [--plugins-dir PATH] restore FILE --yes [--no-safety-backup]
    python scripts/backup.py keygen FILE
    python scripts/backup.py verify FILE [--match-release] [--expected-revision REV]
"""

import argparse
import ast
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import zlib
from collections.abc import Iterator
from contextlib import ExitStack, closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

API_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = API_DIR.parents[1]
sys.path.insert(0, str(API_DIR))

from dotenv import dotenv_values  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.config import Settings  # noqa: E402
from scripts import backup_crypto  # noqa: E402

FORMAT = 2
PREFIX = "mdhaps-"
SUFFIX = ".tar.gz"
MARKER = ".last-backup.json"
OFFSITE_MARKER = ".last-offsite-backup.json"
MOUNT_MARKER = ".mdhaps-offsite"
KEEP_FILES = {".gitkeep", MARKER, OFFSITE_MARKER}
# Only this exact, unedited distribution file can be replaced without a safety backup.
PLUGIN_README_SHA256 = "ec0f2d324fe9b77dbc5d979891e723781fc217abac2e2ebdb162fa3a1cde1311"


class BackupError(Exception):
    pass


# --- database ------------------------------------------------------------------

def database_kind(settings: Settings) -> str:
    backend = make_url(settings.database_url).get_backend_name()
    if backend not in ("sqlite", "postgresql"):
        raise BackupError(f"Unsupported database: {backend}")
    return backend


def sqlite_path(settings: Settings) -> Path:
    return Path(make_url(settings.database_url).database)


def libpq_url(settings: Settings) -> str:
    """Pass the password through the child environment, never the command line."""
    url = make_url(settings.database_url)._replace(drivername="postgresql", password=None)
    return url.render_as_string(hide_password=False)


def _run_pg_tool(settings: Settings, args: list[str]) -> bytes:
    if not shutil.which(args[0]):
        raise BackupError(
            f"{args[0]} not found: install the PostgreSQL client of the server's version "
            "(e.g. apt install postgresql-client-16)"
        )
    env = os.environ.copy()
    password = make_url(settings.database_url).password
    if password is not None:
        env["PGPASSWORD"] = password
    result = subprocess.run(args, capture_output=True, env=env)
    if result.returncode != 0:
        raise BackupError(f"{args[0]} failed: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def _server_major(settings: Settings) -> int | None:
    # Some installations only have pg_dump/pg_restore. Preserve the direct path
    # there, including its fail-fast, single-transaction restore.
    if not shutil.which("psql"):
        return None
    version = _run_pg_tool(settings, [
        "psql", "-X", "-At", "--no-password", "--dbname=" + libpq_url(settings),
        "-c", "SHOW server_version_num",
    ])
    return int(version.strip()) // 10000


def _pg_tool(name: str, major: int | None, archive: Path | None = None) -> str:
    """Prefer a versioned installation to a newer default client on PATH."""
    if major is not None:
        if os.name == "nt":
            root = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "PostgreSQL"
        else:
            root = Path("/usr/lib/postgresql")
        tool = shutil.which(name, path=str(root / str(major) / "bin"))
        # A backup previously taken with a newer pg_dump can use an archive
        # format the server's own pg_restore cannot read.
        if tool and (archive is None or subprocess.run(
            [tool, "--list", str(archive)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        ).returncode == 0):
            return tool
    return name


def _pg_revisions(settings: Settings, source: Path, tool: str) -> list[bytes]:
    # Read only the version rows. Never execute SQL from the dump here.
    data = _run_pg_tool(settings, [
        tool, "--data-only", "--schema=public", "--table=alembic_version",
        "--file=-", str(source),
    ])
    rows = re.search(
        rb"^COPY (?:public\.)?alembic_version \(version_num\) FROM stdin;\n"
        rb"((?:[A-Za-z0-9_]+\n)+)\\\.$", data.replace(b"\r\n", b"\n"), re.MULTILINE,
    )
    return sorted(rows[1].splitlines()) if rows else []


def _dump_revision(settings: Settings, source: Path, *, check: bool = False) -> str | None:
    if database_kind(settings) == "sqlite":
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
            if check and db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise BackupError("Invalid SQLite database")
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='alembic_version'").fetchone():
                return None
            return ",".join(row[0] for row in db.execute(
                "SELECT version_num FROM alembic_version ORDER BY version_num"
            )) or None
    tool = _pg_tool("pg_restore", None, source)
    if check:
        _run_pg_tool(settings, [tool, "--file=" + os.devnull, str(source)])
    revisions = _pg_revisions(settings, source, tool)
    return b",".join(revisions).decode("ascii") or None


def _check_pg_target(settings: Settings, source: Path) -> None:
    """pg_restore --clean can only drop objects that exist in the source dump."""
    psql = ["psql", "-X", "-At", "--no-password", "--set=ON_ERROR_STOP=on",
            "--dbname=" + libpq_url(settings), "-c"]
    state = _run_pg_tool(settings, [*psql, """
        SELECT CASE
          WHEN to_regclass('public.alembic_version') IS NOT NULL THEN 'versioned'
          WHEN EXISTS (
            SELECT 1 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
              AND c.relkind IN ('r', 'p', 'v', 'm', 'f', 'S')
          ) THEN 'unversioned'
          ELSE 'empty'
        END
    """]).strip()
    if state == b"empty":
        return

    major = _server_major(settings)
    restore = _pg_tool("pg_restore", major, source)
    if state == b"versioned":
        current = _run_pg_tool(settings, [*psql, "SELECT version_num FROM public.alembic_version"])
        revisions = _pg_revisions(settings, source, restore)
        if revisions and revisions == sorted(current.splitlines()):
            return
    elif state == b"unversioned":
        # Older sites created directly from models have no Alembic marker.
        # Require matching schema-only exports, ignoring psql's random delimiter.
        def schema(args: list[str]) -> list[bytes]:
            sql = _run_pg_tool(settings, args)
            return [line for line in sql.splitlines()
                    if not re.fullmatch(rb"\\(?:un)?restrict [A-Za-z0-9]+", line)]

        options = ["--schema-only", "--no-owner", "--no-privileges"]
        archived = schema([restore, *options, "--file=-", str(source)])
        if archived and archived == schema([_pg_tool("pg_dump", major), *options,
                                            "--no-password", libpq_url(settings)]):
            return
    raise BackupError(
        "PostgreSQL schema differs from the backup or cannot be verified. "
        "Set DATABASE_URL to a separate empty PostgreSQL database and retry restore. "
        "Do not initialize it before restoring. See docs/en/recovery.md."
    )


def _restore_pre17(settings: Settings, args: list[str], source: Path, *, rebase: bool = False) -> None:
    """pg_restore 17 adds a SET unknown to PostgreSQL 16 and earlier.

    Have pg_restore finish and validate its output before opening a transaction.
    Only edit the generated preamble, in place. COPY data, including lines that
    look exactly like SET statements, and all subsequent SQL stay byte-identical.
    """
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "restore.sql"
        _run_pg_tool(settings, [*args, f"--file={script}", str(source)])
        with script.open("r+b") as sql:
            preamble = re.match(
                rb"(?:--[^\r\n]*\r?\n|\r?\n|\\restrict [A-Za-z0-9]+\r?\n)*"
                rb"SET statement_timeout = 0;\r?\n"
                rb"SET lock_timeout = 0;\r?\n"
                rb"SET idle_in_transaction_session_timeout = 0;\r?\n"
                rb"(SET transaction_timeout = 0;)\r?\n",
                sql.read(8192),
            )
            if not preamble:
                raise BackupError("Unexpected pg_restore preamble. Install the matching client.")
            sql.seek(preamble.start(1))
            sql.write(b"-- ")  # overwrite only SET
        _apply_postgres(settings, script, rebase)


def _apply_postgres(settings: Settings, script: Path, rebase: bool) -> None:
    args = ["psql", "-X", "-q", "--no-password", "--single-transaction", "--set=ON_ERROR_STOP=on",
            f"--dbname={libpq_url(settings)}", f"--file={script}"]
    if rebase:
        # One transaction covers the dump and the path rewrite. Pass the destination
        # as a psql quoted literal, never as a piece of generated SQL.
        sql = script.with_name("rebase.sql")
        sql.write_text(r"""
DO $check$
BEGIN
    IF EXISTS (SELECT FROM public.media WHERE url NOT LIKE '/uploads/%'
               OR substring(url FROM 10) ~ '(^|/)(\.{1,2})?(/|$)'
               OR position(chr(92) in url) > 0 OR position(':' in url) > 0)
    THEN RAISE EXCEPTION 'Unsafe or invalid local media URL'; END IF;
END $check$;
UPDATE public.media SET storage_path = :'uploads' || replace(substring(url FROM 10), '/', :'sep');
""", encoding="utf-8")
        args.extend(["-v", "uploads=" + str(settings.uploads_dir.resolve()) + os.sep,
                     "-v", "sep=" + os.sep, f"--file={sql}"])
    _run_pg_tool(settings, args)


def _media_path(uploads: Path, url: str) -> Path:
    if not isinstance(url, str) or not url.startswith("/uploads/"):
        raise BackupError("Unsafe or invalid local media URL")
    relative = url.removeprefix("/uploads/")
    if (":" in relative or "\\" in relative or "\0" in relative
            or any(part in {"", ".", ".."} for part in relative.split("/"))):
        raise BackupError("Unsafe or invalid local media URL")
    return uploads / relative


def _pg_media_rows(settings: Settings, source: Path, table: str,
                   columns: tuple[str, ...]) -> Iterator[tuple[str, ...]]:
    """Read only selected fields of pg_dump COPY data without executing SQL or contacting a server."""
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "media.sql"
        _run_pg_tool(settings, [
            _pg_tool("pg_restore", None, source), "--data-only", "--schema=public",
            "--table=" + table, "--file=" + str(script), str(source),
        ])
        # Stream one row at a time. Long captions, file paths and variants are not needed.
        with script.open("rb") as lines:
            for line in lines:
                if line.startswith(b"INSERT "):
                    raise BackupError("Expected PostgreSQL COPY data for media verification")
                if not line.startswith(b"COPY "):
                    continue
                header = re.fullmatch(
                    rb"COPY (?:public\.)?" + table.encode() + rb" \(([^)]+)\) FROM stdin;",
                    line.rstrip(b"\r\n"),
                )
                if not header:
                    raise BackupError("Unsupported PostgreSQL media dump")
                names = header[1].decode("ascii").split(", ")
                if not all(column in names for column in columns):
                    raise BackupError("Missing PostgreSQL media columns")
                indices = [names.index(column) for column in columns]
                for row in lines:
                    row = row.rstrip(b"\r\n")
                    if row == b"\\.":
                        break
                    cells = row.split(b"\t")
                    if len(cells) != len(names):
                        raise BackupError("Invalid PostgreSQL media row")
                    # IDs, local URLs, sizes and hexadecimal digests need no COPY escapes.
                    if any(b"\\" in cells[index] for index in indices):
                        raise BackupError("Invalid PostgreSQL media field")
                    yield tuple(cells[index].decode("utf-8") for index in indices)
                else:
                    raise BackupError("Truncated PostgreSQL media data")


def _verify_original(uploads: Path, url: str, size: int, digest: str | None) -> None:
    path = _media_path(uploads, url)
    if not path.is_file() or path.stat().st_size != size:
        raise BackupError("Missing media original or size mismatch in backup. Stop writes and retry.")
    if digest is not None:
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise BackupError("Media original checksum mismatch in backup. Check uploads and retry.")


def _verify_media(settings: Settings, source: Path, uploads: Path) -> None:
    """Compare the extracted files with the database snapshot, never with the live site."""
    if database_kind(settings) == "sqlite":
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "media" not in tables:  # A safety backup may cover an uninitialized installation.
                return
            query = "SELECT url, size, NULL FROM media"
            if "media_fingerprints" in tables:
                query = ("SELECT m.url, m.size, f.digest FROM media m "
                         "LEFT JOIN media_fingerprints f ON f.media_id = m.id")
            for url, size, digest in db.execute(query):
                _verify_original(uploads, url, size, digest)
        return

    # Older releases may have no fingerprint table or only partially indexed media.
    hashes = dict(_pg_media_rows(settings, source, "media_fingerprints", ("media_id", "digest")))
    for media_id, url, size in _pg_media_rows(settings, source, "media", ("id", "url", "size")):
        _verify_original(uploads, url, int(size), hashes.get(media_id))


def _rebase_sqlite(source: Path, uploads: Path) -> None:
    # Always operate on the extracted copy, before replacing the site's database.
    with closing(sqlite3.connect(source)) as db, db:
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise BackupError("Invalid SQLite database")
        changes = []
        for media_id, url in db.execute("SELECT id, url FROM media"):
            changes.append((str(_media_path(uploads, url)), media_id))
        db.executemany("UPDATE media SET storage_path = ? WHERE id = ?", changes)


def dump_database(settings: Settings, target: Path) -> str:
    """Write the database to target; returns its file name inside the backup."""
    if database_kind(settings) == "sqlite":
        source = sqlite_path(settings)
        if not source.exists():
            raise BackupError(f"SQLite database not found: {source}")
        src, dst = sqlite3.connect(source), sqlite3.connect(target)
        try:
            src.backup(dst)  # consistent even while the API is writing
        finally:
            src.close()
            dst.close()
        return "database.sqlite"

    tool = _pg_tool("pg_dump", _server_major(settings))
    _run_pg_tool(settings, [tool, "--no-password", "--format=custom", "--no-owner",
                            "--no-privileges", f"--file={target}", libpq_url(settings)])
    return "database.dump"


def load_database(settings: Settings, source: Path, *, rebase: bool = False) -> None:
    if database_kind(settings) == "sqlite":
        if rebase:
            _rebase_sqlite(source, settings.uploads_dir.resolve())
        sqlite_path(settings).parent.mkdir(parents=True, exist_ok=True)
        src, dst = sqlite3.connect(source), sqlite3.connect(sqlite_path(settings))
        try:
            src.backup(dst)  # overwrites in place; open connections see the new data
        finally:
            src.close()
            dst.close()
        return

    major = _server_major(settings)
    tool = _pg_tool("pg_restore", major, source)
    args = [tool, "--clean", "--if-exists", "--no-owner", "--no-privileges"]
    if major is not None and major < 17:
        version = _run_pg_tool(settings, [tool, "--version"])
        match = re.search(rb"\b(\d+)\.", version)
        if match and int(match[1]) >= 17:
            _restore_pre17(settings, args, source, rebase=rebase)
            return
    if rebase:
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "restore.sql"
            _run_pg_tool(settings, [*args, f"--file={script}", str(source)])
            _apply_postgres(settings, script, True)
        return
    _run_pg_tool(settings, [*args, "--no-password", "--single-transaction",
                            f"--dbname={libpq_url(settings)}", str(source)])


# --- helpers ---------------------------------------------------------------------

def git_commit() -> str | None:
    if not (REPO_ROOT / ".git").exists():
        return None  # Never attribute an installation to a parent repository.
    try:
        # the checkout belongs to the service user; git refuses it to root without this
        result = subprocess.run(["git", "-c", f"safe.directory={REPO_ROOT}", "-C", str(REPO_ROOT),
                                 "rev-parse", "HEAD"],
                                capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def site_version() -> str | None:
    """Read the selected site's literal version without importing the old application."""
    module = API_DIR / "app/__init__.py"
    try:
        if not module.is_file() or module.is_symlink() or module.stat().st_size > 65536:
            return None
        statements = ast.parse(module.read_text(encoding="utf-8-sig")).body
    except (OSError, UnicodeError, SyntaxError, RecursionError):
        # Unknown metadata on an older installation must not prevent a backup.
        return None
    for node in statements:
        if (isinstance(node, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "__version__" for t in node.targets)
                and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
            return node.value.value
    return None


def api_fingerprint() -> str:
    """Identify API source and migrations even for an installation without Git."""
    digest = hashlib.sha256()
    for folder in ("app", "alembic"):
        for path in sorted((API_DIR / folder).rglob("*.py"), key=lambda p: p.as_posix()):
            digest.update(path.relative_to(API_DIR).as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).digest())
    return digest.hexdigest()


def backups_dir(settings: Settings, override: str | None) -> Path:
    path = Path(override) if override else settings.backups_dir
    # Never chmod an existing shared destination supplied by the operator.
    # The archive itself is always created with owner-only permissions.
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def list_backups(directory: Path) -> list[Path]:
    """Newest first"""
    return sorted(directory.glob(f"{PREFIX}*{SUFFIX}"), reverse=True)


def _directories(settings: Settings, plugins_dir: Path | None, *protected: Path) -> dict[str, Path]:
    """Never let a restore replace the code, its own archive, the DB or another data directory."""
    paths = {"uploads": settings.uploads_dir, "config": settings.config_dir,
             "plugins": plugins_dir if plugins_dir is not None else REPO_ROOT / "plugins"}
    protected_paths = [REPO_ROOT, API_DIR, API_DIR / ".env", settings.backups_dir, *protected]
    if database_kind(settings) == "sqlite":
        protected_paths.append(sqlite_path(settings))
    resolved = {key: path.resolve() for key, path in paths.items()}
    for key, root in resolved.items():
        if (paths[key].is_symlink() or (root.exists() and not root.is_dir())
                or any(entry.resolve().is_relative_to(root) for entry in protected_paths)
                or any(path.is_relative_to(root) for name, path in resolved.items() if name != key)):
            raise BackupError(f"Unsafe or overlapping {key} path: {root}")
    return resolved


def _add_tree(archive: tarfile.TarFile, name: str, directory: Path) -> None:
    def filter_entry(entry: tarfile.TarInfo) -> tarfile.TarInfo | None:
        leaf = PurePosixPath(entry.name).name
        if leaf in KEEP_FILES or leaf.startswith(".last-backup-"):
            return None
        if not (entry.isfile() or entry.isdir()):
            raise BackupError(f"Unsupported link or special file: {entry.name}")
        return entry

    if directory.exists():
        archive.add(directory, arcname=name, filter=filter_entry)
    else:
        # An explicitly empty directory is different from a missing archive member.
        info = tarfile.TarInfo(name)
        info.type = tarfile.DIRTYPE
        archive.addfile(info)


def _record_success(settings: Settings, target: Path, name: str = MARKER, **metadata) -> None:
    settings.config_dir.mkdir(parents=True, exist_ok=True)
    info = {"completed_at": datetime.now(UTC).isoformat(), "size_bytes": target.stat().st_size,
            "format": FORMAT, **metadata}
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=settings.config_dir,
                                     prefix=".last-backup-", delete=False) as marker:
        temporary = Path(marker.name)
        json.dump(info, marker)
    try:
        # The archive stays root-only. The API only needs the timestamp and size.
        temporary.chmod(0o644)
        temporary.replace(settings.config_dir / name)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def _restore_tree(source: Path, target: Path):
    """Keep the mount point. Roll back file changes if any copy or DB transaction fails."""
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".mdhaps-restore-", dir=target) as tmp:
        staging = Path(tmp)
        old, new = staging / "old", staging / "new"
        old.mkdir()
        new.mkdir()
        if source.exists():
            shutil.copytree(source, new, dirs_exist_ok=True)
            # Scheduled backups run as root but the API edits files as the site owner.
            if os.name == "posix" and os.geteuid() == 0:
                owner = target.stat()
                for entry in new.rglob("*"):
                    os.chown(entry, owner.st_uid, owner.st_gid, follow_symlinks=False)
        previous = [entry for entry in target.iterdir() if entry != staging and entry.name not in KEEP_FILES]
        installed = []
        try:
            for entry in previous:
                entry.replace(old / entry.name)
            for entry in new.iterdir():
                if entry.name in KEEP_FILES:
                    continue
                installed.append(entry.replace(target / entry.name))
            yield
        except BaseException:
            for entry in installed:
                entry.replace(new / entry.name)
            for entry in old.iterdir():
                entry.replace(target / entry.name)
            raise


def safe_extract(archive: tarfile.TarFile, target: Path) -> None:
    """Extract only regular files and directories that stay inside target."""
    root = target.resolve()
    for member in archive.getmembers():
        destination = (root / member.name).resolve()
        if (not (member.isfile() or member.isdir()) or destination == root
                or not destination.is_relative_to(root) or member.name.startswith("/") or "\\" in member.name
                or ".." in PurePosixPath(member.name).parts or PureWindowsPath(member.name).drive):
            raise BackupError(f"Unsafe entry in the backup: {member.name}")
    try:
        archive.extractall(root, filter="data")
    except TypeError:  # Python without extraction filters; entries were checked above
        archive.extractall(root)


# --- commands --------------------------------------------------------------------

def _prune(directory: Path, label: str | None, keep: int | None, suffix: str) -> None:
    if not keep:
        return
    ending = f"{'-' + label if label else ''}{suffix}"
    pattern = re.compile(re.escape(PREFIX) + r"\d{8}-\d{6}-\d{3}" + re.escape(ending))
    group = sorted((p for p in directory.iterdir() if pattern.fullmatch(p.name)), reverse=True)
    for old in group[keep:]:
        old.unlink()


def _check_paths(key_file: Path | None, offsite: Path | None, *local: Path) -> None:
    for root in (REPO_ROOT, *local):
        root = root.resolve()
        if key_file and key_file.resolve().is_relative_to(root):
            raise BackupError("Keep the backup key outside the site, its data and local archives")
        if offsite and (offsite.resolve().is_relative_to(root) or root.is_relative_to(offsite.resolve())):
            raise BackupError("Use a separate offsite directory outside the installation and its data")
    if offsite and key_file and key_file.resolve().is_relative_to(offsite.resolve()):
        raise BackupError("Keep the backup key outside the offsite directory")


def _export(settings: Settings, target: Path, offsite: Path, key_file: Path,
            label: str | None, keep: int | None) -> None:
    # When the volume goes away its empty mount point can still be writable.
    marker = offsite / MOUNT_MARKER
    if marker.is_symlink() or not marker.is_file():
        raise BackupError(f"Offsite storage unavailable (missing {marker})")
    key = backup_crypto.read_key(key_file)
    remote = offsite / (target.name + backup_crypto.EXTENSION)
    if remote.exists():
        raise BackupError(f"{remote} already exists")
    with tempfile.TemporaryDirectory(prefix=".upload-", dir=offsite) as staging:
        partial = Path(staging) / remote.name
        digest = backup_crypto.encrypt(target, partial, key)
        with _open_backup(settings, partial, key_file=key_file, verify=True,
                          match_release=True, expected_digest=digest) as (manifest, _):
            partial.replace(remote)
    _prune(offsite, label, keep, SUFFIX + backup_crypto.EXTENSION)
    _record_success(settings, remote, OFFSITE_MARKER, filename=remote.name,
                    revision=manifest["revision"], api_sha256=manifest["api_sha256"])


def create_backup(settings: Settings, directory: Path, label: str | None = None,
                  keep: int | None = None, *, plugins_dir: Path | None = None,
                  offsite: Path | None = None, key_file: Path | None = None) -> Path:
    if label and not label.replace("-", "").replace("_", "").isalnum():
        raise BackupError("Label may contain only letters, digits, '-' and '_'")
    if keep is not None and keep < 0:
        raise BackupError("Retention must be nonnegative")
    directories = _directories(settings, plugins_dir, directory)
    _check_paths(key_file, offsite, directory, settings.backups_dir, *directories.values())
    # Fixed-width UTC time with milliseconds: names sort by age
    now = datetime.now(UTC)
    stamp = f"{now:%Y%m%d-%H%M%S}-{now.microsecond // 1000:03d}"
    name = f"{PREFIX}{stamp}{'-' + label if label else ''}{SUFFIX}"
    target = directory / name
    if target.exists():
        raise BackupError(f"{target} already exists")
    env_file = API_DIR / ".env"

    with tempfile.TemporaryDirectory() as tmp:
        db_file = Path(tmp) / "database"
        db_name = dump_database(settings, db_file)
        manifest = {
            "format": FORMAT,
            "created_at": datetime.now(UTC).isoformat(),
            "app_version": site_version(),
            "git_commit": git_commit(),
            "api_sha256": api_fingerprint(),
            "revision": _dump_revision(settings, db_file),
            "database": database_kind(settings),
            "database_file": db_name,
        }

        with tempfile.TemporaryDirectory(dir=directory, prefix=".backup-") as staging:
            partial = Path(staging) / name
            with backup_crypto.private_file(partial) as raw, tarfile.open(fileobj=raw, mode="w:gz") as archive:
                data = json.dumps(manifest, indent=2).encode()
                info = tarfile.TarInfo("manifest.json")
                info.size = len(data)
                info.mtime = int(datetime.now(UTC).timestamp())
                archive.addfile(info, io.BytesIO(data))
                archive.add(db_file, arcname=db_name)
                for arcname, path in directories.items():
                    _add_tree(archive, arcname, path)
                if env_file.exists():
                    archive.add(env_file.resolve(), arcname="api.env")
            with _open_backup(settings, partial, verify=True, match_release=True):
                partial.replace(target)

    _record_success(settings, target)
    if offsite or key_file:
        if not (offsite and key_file):
            raise BackupError("Set both MDHAPS_OFFSITE_DIR and MDHAPS_BACKUP_KEY_FILE")
        _export(settings, target, offsite, key_file, label, keep)
    _prune(directory, label, keep, SUFFIX)
    return target


def read_manifest(path: Path) -> dict:
    with tarfile.open(path, "r:gz") as archive:
        member = archive.extractfile("manifest.json")
        if member is None:
            raise BackupError(f"{path.name}: no manifest.json")
        manifest = json.load(member)
        if not isinstance(manifest, dict):
            raise BackupError(f"{path.name}: expected a JSON object in manifest.json")
        return manifest


@contextmanager
def _open_backup(settings: Settings | None, path: Path, *, key_file: Path | None = None,
                 verify: bool = False, expected_digest: str | None = None,
                 expected_revision: str | None = None, match_release: bool = False):
    with tempfile.TemporaryDirectory() as tmp:
        if path.suffix == backup_crypto.EXTENSION:
            if not key_file:
                raise BackupError("Set MDHAPS_BACKUP_KEY_FILE to read an encrypted backup")
            plain = Path(tmp) / "archive.tar.gz"
            digest = backup_crypto.decrypt(path, plain, backup_crypto.read_key(key_file))
            if expected_digest is not None and digest != expected_digest:
                raise BackupError("Offsite backup differs from the local archive")
            path = plain
        extracted = Path(tmp) / "extracted"
        extracted.mkdir()
        manifest = _unpack(settings, path, extracted, verify, expected_revision, match_release)
        yield manifest, extracted


def _unpack(settings: Settings | None, path: Path, destination: Path, verify: bool,
            expected_revision: str | None, match_release: bool) -> dict:
    manifest = read_manifest(path)
    if manifest.get("format") not in (1, FORMAT):
        raise BackupError(f"Unknown backup format: {manifest.get('format')}")
    if settings is None:
        # Offline verification never connects to the source or destination DB.
        # A disaster-recovery host may not yet have any application secrets.
        kind = manifest.get("database")
        if kind not in ("sqlite", "postgresql"):
            raise BackupError("Unknown database type")
        settings = Settings.model_construct(database_url=kind + ":///offline")
    if manifest["database"] != database_kind(settings):
        raise BackupError(
            f"The backup holds a {manifest['database']} database, "
            f"but DATABASE_URL is {database_kind(settings)}"
        )

    if match_release and manifest.get("api_sha256") != api_fingerprint():
        raise BackupError("API code and migrations differ from the backup or have no fingerprint")
    db_name = "database.sqlite" if database_kind(settings) == "sqlite" else "database.dump"
    if manifest.get("database_file") != db_name:
        raise BackupError("Invalid database file in manifest")

    with gzip.open(path, "rb") as stream, tarfile.open(fileobj=stream, mode="r:") as archive:
        safe_extract(archive, destination)
        # tar can stop at its own end marker before gzip verifies its trailer.
        while stream.read(backup_crypto.CHUNK):
            pass
    source = destination / db_name
    if not source.is_file() or source.stat().st_size == 0:
        raise BackupError("Missing database dump")
    for name in ("uploads", "config", "plugins"):
        if (manifest["format"] == FORMAT or (destination / name).exists()) and not (destination / name).is_dir():
            raise BackupError(f"Missing or invalid {name} directory")
    revision = _dump_revision(settings, source, check=verify)
    if manifest.get("revision", revision) != revision:
        raise BackupError("Database revision differs from the manifest")
    if expected_revision is not None and expected_revision != revision:
        raise BackupError(f"Expected database revision {expected_revision}, got {revision}")
    _verify_media(settings, source, destination / "uploads")
    return {**manifest, "revision": revision}


def _contains_site_data(name: str, folder: Path) -> bool:
    """Only pristine placeholders are disposable on a first SQLite restore."""
    if not folder.exists():
        return False
    for entry in folder.iterdir():
        if entry.is_symlink() or not entry.is_file():
            return True
        if entry.name == ".gitkeep" and entry.stat().st_size == 0:
            continue
        if (name == "plugins" and folder == REPO_ROOT.resolve() / "plugins"
                and entry.name == "README.md" and entry.stat().st_size <= 1024):
            body = entry.read_bytes().replace(b"\r\n", b"\n")
            if hashlib.sha256(body).hexdigest() == PLUGIN_README_SHA256:
                continue
        return True
    return False


def restore_backup(settings: Settings, path: Path, safety_dir: Path | None, *,
                   plugins_dir: Path | None = None, key_file: Path | None = None,
                   expected_revision: str | None = None, match_release: bool = False) -> Path | None:
    """Restore database, uploads and config; returns the safety backup, if made."""
    directories = _directories(settings, plugins_dir, path)
    _check_paths(key_file, None, settings.backups_dir, *directories.values())
    with _open_backup(settings, path, key_file=key_file, expected_revision=expected_revision,
                      match_release=match_release) as (manifest, extracted):
        if manifest["format"] == 1:
            directories.pop("plugins")  # Older archives never contained code.
        source = extracted / manifest["database_file"]
        if database_kind(settings) == "postgresql":
            _check_pg_target(settings, source)
        safety = None
        if safety_dir and (database_kind(settings) != "sqlite" or sqlite_path(settings).is_file()):
            safety = create_backup(settings, safety_dir, label="pre-restore", plugins_dir=plugins_dir)
        elif safety_dir and any(_contains_site_data(name, folder) for name, folder in directories.items()):
            raise BackupError("Target database is missing but data directories are not empty")
        with ExitStack() as stack:
            for name, target in directories.items():
                stack.enter_context(_restore_tree(extracted / name, target))
            load_database(settings, source, rebase=True)
    return safety


def _size(path: Path) -> str:
    size = path.stat().st_size
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return ""


def _select_site(site: Path | None) -> None:
    global REPO_ROOT, API_DIR
    if site:
        REPO_ROOT = site.resolve(strict=True)
        API_DIR = REPO_ROOT / "core/api"
        if not (API_DIR / "app/db/init_db.py").is_file():
            raise BackupError(f"Not an MDHAPS installation: {REPO_ROOT}")
        os.chdir(API_DIR)


def _site_settings(site: Path | None) -> Settings:
    settings = Settings(_env_file=API_DIR / ".env")
    if site:
        # Defaults in Settings are relative to the *running* copy of the script.
        for field, relative in (("uploads_dir", "content/uploads"), ("config_dir", "config"),
                                ("backups_dir", "backups")):
            if field not in settings.model_fields_set:
                setattr(settings, field, REPO_ROOT / relative)
    return settings


def _storage_paths() -> tuple[Path | None, Path | None]:
    values = dotenv_values(API_DIR / ".env")

    def get(name: str) -> Path | None:
        value = os.environ.get(name, values.get(name))
        if not value:
            return None
        path = Path(value)
        if not path.is_absolute():
            raise BackupError(f"{name} must be an absolute path")
        return path

    return get("MDHAPS_OFFSITE_DIR"), get("MDHAPS_BACKUP_KEY_FILE")


def main() -> int:
    parser = argparse.ArgumentParser(description="Back up and restore an MDHAPS site")
    parser.add_argument("--site-dir", type=Path, help="Target another installation, e.g. an older version")
    parser.add_argument("--dir", help="Backups directory (default: BACKUPS_DIR)")
    parser.add_argument("--plugins-dir", type=Path, help="Local plugins (default: <site>/plugins)")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create", help="Make a backup")
    create.add_argument("--label", help="Suffix for the file name, e.g. before-update")
    create.add_argument("--keep", type=int, default=10,
                        help="Keep this many newest backups with the same label (0: all)")

    commands.add_parser("list", help="List backups, newest first")
    keygen = commands.add_parser("keygen", help="Create a private backup key outside the site")
    keygen.add_argument("path", type=Path)

    verify = commands.add_parser("verify", help="Check an archive without touching site data")
    verify.add_argument("--extract-env", type=Path, help="Save api.env to a new private file")
    restore = commands.add_parser("restore", help="Restore a backup (stop the API first)")
    for command in (verify, restore):
        command.add_argument("file", help="Backup file, or its name in the backups directory")
        command.add_argument("--match-release", action="store_true", help="Require identical API and migrations")
        command.add_argument("--expected-revision", help="Require this exact Alembic revision")
    restore.add_argument("--yes", action="store_true", help="Really replace the current data")
    restore.add_argument("--no-safety-backup", action="store_true",
                         help="Do not back up the current state first")

    args = parser.parse_args()
    try:
        if args.command == "keygen":
            _check_paths(args.path, _storage_paths()[0], args.site_dir or REPO_ROOT)
            backup_crypto.keygen(args.path)
            print("Backup key created. Store a separate protected copy.")
            return 0
        if args.site_dir:
            if args.command in ("restore", "verify"):
                args.file = str(Path(args.file).resolve()) if Path(args.file).exists() else args.file
            if args.dir:
                args.dir = str(Path(args.dir).resolve())
            if args.plugins_dir:
                args.plugins_dir = args.plugins_dir.resolve()
            if args.command == "verify" and args.extract_env:
                args.extract_env = args.extract_env.resolve()
        _select_site(args.site_dir)
        if args.command == "verify":
            settings = None
            directory = Path(args.dir or os.getenv("BACKUPS_DIR")
                             or dotenv_values(API_DIR / ".env").get("BACKUPS_DIR") or REPO_ROOT / "backups")
        else:
            settings = _site_settings(args.site_dir)
            directory = backups_dir(settings, args.dir)
        offsite, key_file = _storage_paths()
        if args.command == "create":
            path = create_backup(settings, directory, args.label, args.keep or None, plugins_dir=args.plugins_dir,
                                 offsite=offsite, key_file=key_file)
            print(f"Backup created: {path} ({_size(path)})")
            if offsite:
                print(f"Offsite backup verified: {offsite / (path.name + backup_crypto.EXTENSION)}")

        elif args.command == "list":
            backups = list_backups(directory)
            if not backups:
                print(f"No backups in {directory}")
            for path in backups:
                manifest = read_manifest(path)
                commit = (manifest.get("git_commit") or "")[:8]
                print(f"{path.name}  {_size(path):>9}  {manifest['database']:<10}  {commit}")

        elif args.command in ("verify", "restore"):
            path = Path(args.file)
            if not path.exists():
                path = directory / args.file
            if not path.exists():
                raise BackupError(f"Backup not found: {args.file}")
            if offsite and path.resolve().is_relative_to(offsite.resolve()) and path.suffix != backup_crypto.EXTENSION:
                raise BackupError("Only encrypted archives are accepted from the offsite directory")
            if args.command == "verify":
                with _open_backup(settings, path, key_file=key_file, verify=True,
                                  expected_revision=args.expected_revision,
                                  match_release=args.match_release) as (manifest, extracted):
                    if args.extract_env:
                        if offsite and args.extract_env.resolve().is_relative_to(offsite.resolve()):
                            raise BackupError("Do not write secrets to offsite storage")
                        with (extracted / "api.env").open("rb") as src, backup_crypto.private_file(args.extract_env) as dst:
                            shutil.copyfileobj(src, dst)
                    print(json.dumps(manifest, sort_keys=True))
                return 0
            if not args.yes:
                print("This replaces the database, uploads, config and bundled plugin code.\n"
                      "Only restore a trusted archive. Stop the API and plugin host, then run with --yes.")
                return 2
            safety = restore_backup(settings, path, None if args.no_safety_backup else directory,
                                    plugins_dir=args.plugins_dir, key_file=key_file,
                                    expected_revision=args.expected_revision, match_release=args.match_release)
            if safety:
                print(f"Current state saved to {safety}")
            print(f"Restored {path.name}. Restart the API and plugin host and rebuild the search index.")
    except (BackupError, tarfile.TarError, EOFError, OSError, ValueError, sqlite3.Error, KeyError, zlib.error) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
