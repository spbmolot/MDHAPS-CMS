"""Run the trusted Fleet recovery worker without sharing the console environment."""

import hashlib
import json
import math
import os
import subprocess
import sys
import tarfile
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.services.fleet_ops import SOURCE, FleetError, _env

CHECKS = ("database", "media", "config", "imports", "search", "login", "publish", "submission")


def _worker() -> tuple[list[str], str]:
    handler = os.environ.get("FLEET_RECOVERY_RUNNER")
    if not handler:
        script = SOURCE / "deploy/installers/fleet_recovery.py"
        return [sys.executable, "-I", "-B", "-X", "utf8", str(script)], "isolated"
    path = Path(handler)
    if not path.is_absolute() or not path.is_file() or path.resolve() != path:
        raise FleetError("recovery_failed")
    # The installer chooses an executable (e.g. an SSH wrapper), never an HTTP caller.
    return [str(path)], "external"


def _manifest(path: Path) -> dict[str, Any]:
    with tarfile.open(path, "r|gz") as stream:
        entry = stream.next()
        if not entry or not entry.isfile() or entry.name != "manifest.json" or entry.size > 8192:
            raise ValueError("Missing manifest")
        fp = stream.extractfile(entry)
        if fp is None:
            raise ValueError("Invalid manifest")
        data: dict[str, Any] = json.load(fp)
        if data["format"] != 2 or data["database"] not in {"sqlite", "postgresql"}:
            raise ValueError("Unsupported archive")
        return data


def verify(archive: Path, *, expected_sha256: str | None = None) -> dict[str, Any]:
    """Return only measured values. No host output, credentials or paths leave this boundary."""
    try:
        command, mode = _worker()
        if not archive.is_file() or archive.resolve() != archive:
            raise ValueError("Invalid archive path")
        with archive.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
            if expected_sha256 is not None and digest != expected_sha256:
                raise ValueError("Different archive")
            manifest = _manifest(archive)
            snapshot = datetime.fromisoformat(manifest["created_at"])
            started = datetime.now(UTC)
            if snapshot > started or not manifest.get("revision"):
                raise ValueError("Invalid snapshot")
            source.seek(0)
            start = time.monotonic()
            with tempfile.TemporaryDirectory(
                prefix="fleet-check-"
            ) as work, tempfile.TemporaryFile() as out:
                subprocess.run(
                    command,
                    stdin=source,
                    stdout=out,
                    stderr=subprocess.DEVNULL,
                    cwd=work,
                    env=_env(),
                    timeout=1800,
                    check=True,
                )
                out.seek(0)
                data = json.loads(out.read(4097))
                if out.tell() > 4096:
                    raise ValueError("Oversized result")
            elapsed_ms = math.ceil((time.monotonic() - start) * 1000)
            if data != {
                "sha256": digest,
                "database": manifest["database"],
                "revision": manifest["revision"],
                "checks": list(CHECKS),
            }:
                raise ValueError("Incomplete recovery")
            source.seek(0)
            if hashlib.file_digest(source, "sha256").hexdigest() != digest or not os.path.samestat(
                archive.stat(), os.fstat(source.fileno())
            ):
                raise ValueError("Archive changed")
        return {
            "checked_at": datetime.now(UTC).isoformat(),
            "duration_ms": elapsed_ms,
            "rpo_seconds": math.ceil((started - snapshot).total_seconds()),
            "checks": list(CHECKS),
            "mode": mode,
        }
    except Exception:
        raise FleetError("recovery_failed") from None
