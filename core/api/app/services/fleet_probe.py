"""An independent observer on an operator-selected host, never a URL from the browser."""

import json
import os
import secrets
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.schemas.fleet import Site
from app.services.fleet_ops import FleetError, _env


def runner() -> Path | None:
    path = Path(os.environ.get("FLEET_PROBE_RUNNER", ""))
    return path if path.is_absolute() and path.is_file() else None


def age(site: Site) -> None:
    if site.probed_at and site.probed_at < datetime.now(UTC) - timedelta(minutes=15):
        site.probe_status = "stale"


def probe(site: Site) -> None:
    command = runner()
    if command is None or not site.domain or not site.cms_version:
        raise FleetError("probe_missing")
    request = {"domain": site.domain, "version": site.cms_version, "nonce": secrets.token_hex(24)}
    site.probed_at = datetime.now(UTC)
    site.probe_status = "failed"
    try:
        result = subprocess.run(
            [str(command)],
            cwd=command.parent,
            input=json.dumps(request).encode(),
            env=_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=True,
        )
        if len(result.stdout) > 4096 or json.loads(result.stdout) != {**request, "status": "ready"}:
            raise FleetError("probe_failed")
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        raise FleetError("probe_failed") from exc
    site.probe_status = "ready"
