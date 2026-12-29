"""Run on an independent observer, with a fixed list of domains set by the operator."""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core/api"))
from app.services.domain_proof import Remote  # noqa: E402


def check(data: dict, domains: list[str]) -> dict:
    domain = data["domain"]
    if (
        set(data) != {"domain", "nonce", "version"}
        or domain not in domains
        or not re.fullmatch(r"[a-z0-9.-]{1,253}", domain)
        or not re.fullmatch(r"[a-f0-9]{48}", data["nonce"])
        or not isinstance(data["version"], str)
        or not data["version"]
    ):
        raise ValueError("Unapproved observation")
    # Use the same bounded, public-only TLS transport as the domain verifier.
    remote = Remote("https://" + domain, timeout=8, retries=0)
    raw, _ = remote._request("/api/health/ready", {"application/json"}, 16384)
    health = json.loads(raw)
    if health.get("status") != "ready" or health.get("version") != data["version"]:
        raise ValueError("Public API is not ready")
    page, _ = remote._request("/", {"text/html"}, 65536, prefix=True)
    if not page.strip():
        raise ValueError("Empty public page")
    return {**data, "status": "ready"}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--allow", required=True, action="append", help="Exact DNS name (repeatable)")
    options = cli.parse_args()
    try:
        print(json.dumps(check(json.loads(sys.stdin.buffer.read(4097)), options.allow)))
    except Exception:
        sys.exit("Observation failed")
