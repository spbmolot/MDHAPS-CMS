"""Compare the running Next.js build with the installed theme and API."""

import argparse
import json
from http.client import HTTPConnection, HTTPException
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_RESPONSE = 128 * 1024


def get_json(port: int, path: str) -> dict:
    if not 1 <= port <= 65535:
        raise ValueError("Invalid local port")
    # Always use the loopback listener directly. No proxy, redirects or cookies.
    conn = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("GET", path, headers={"Accept": "application/json"})
        with conn.getresponse() as response:
            if response.status != 200 or response.headers.get_content_type() != "application/json":
                raise ValueError(f"Expected a JSON response from {path} (HTTP {response.status})")
            raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise ValueError(f"Oversized response from {path}")
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ValueError(f"Expected a JSON object from {path}")
            return result
    finally:
        conn.close()


def verify(theme: str, theme_port: int, api_port: int) -> None:
    if theme not in ("studio", "default"):
        raise ValueError("Unsupported theme")
    manifest = json.loads((ROOT / "themes" / theme / "theme.json").read_text(encoding="utf8"))
    actual = get_json(theme_port, "/api/theme-runtime")
    if actual.get("theme") != theme or get_json(api_port, "/api/settings/theme").get("theme") != theme:
        raise ValueError("Installed theme, API and Next.js build disagree")
    for key in ("version", "locales", "pageBlocks", "reservedSlugs"):
        if key not in manifest or actual.get(key) != manifest[key]:
            raise ValueError(f"Wrong {theme} build, check {key}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("theme", choices=("default", "studio"))
    parser.add_argument("theme_port", type=int)
    parser.add_argument("api_port", type=int)
    args = parser.parse_args()
    try:
        verify(args.theme, args.theme_port, args.api_port)
    except (ValueError, OSError, HTTPException) as exc:
        raise SystemExit(f"Theme verification failed. {exc}") from None
    print(f"API and Next.js match the installed {args.theme} manifest.")
