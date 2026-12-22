"""Reject local files in the committed tree, including files added with git add -f."""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCAL_NAMES = {
    ".devin", ".claude", ".codex", ".cursor", ".windsurf", ".idea", ".vscode",
    "agents.md", "claude.md", ".cursorrules", ".windsurfrules", ".ds_store", "thumbs.db",
    ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", ".ruff_cache",
    ".next", ".turbo", "dist", "coverage", "playwright-report", "blob-report",
    ".playwright-mcp", ".auth", "test-results", "e2e-data", "data.ms", "dumps", "backups",
    ".ssh", ".aws", ".npmrc", ".pypirc", ".netrc", ".git-credentials", ".envrc",
    "credentials.json", "secrets.json", "storage-state.json", "storagestate.json",
    "id_rsa", "id_dsa", "id_ed25519", "id_ecdsa",
}
LOCAL_SUFFIXES = (
    ".key", ".pem", ".p12", ".pfx", ".p8", ".ppk", ".jks", ".har", ".trace", ".network",
    ".db", ".sqlite", ".sqlite3", ".dump", ".bak", ".log", ".err", ".pyc", ".tsbuildinfo",
    ".zip", ".tar", ".tgz", ".tar.gz", ".tar.gz.enc", ".swp", ".swo", "~",
)
RUNTIME = (
    "config/", "content/", "data/", "plugins/", "public/", "logs/",
    "core/content/", "core/api/content/", "core/api/data/", "playwright/.auth/",
)
ALLOWED = {
    "config/.gitkeep", "data/.gitkeep", "content/uploads/.gitkeep",
    "content/cache/.gitkeep", "plugins/README.md",
}


def blocked(path: str) -> bool:
    if path in ALLOWED:
        return False
    name = path.casefold().replace("\\", "/")
    if name.startswith(RUNTIME):
        return True
    for part in name.split("/"):
        if part in LOCAL_NAMES or part.endswith(LOCAL_SUFFIXES):
            return True
        if part.startswith(".env") and not re.fullmatch(r"\.env(?:\.[a-z0-9_-]+)*\.example", part):
            return True
        if re.search(r"\.(?:db|sqlite3?)-(wal|shm|journal)$", part):
            return True
    return False


def tracked():
    data = subprocess.check_output(["git", "ls-tree", "-rz", "--name-only", "HEAD"], cwd=ROOT)
    return [item.decode("utf-8", "surrogateescape") for item in data.split(b"\0") if item]


def main():
    paths = tracked()
    invalid = [path for path in paths if blocked(path)]
    if invalid:
        for path in invalid[:30]:
            print(f"Remove local file from the Git tree: {ascii(path)}", file=sys.stderr)
        sys.exit(f"Rejected {len(invalid)} tracked paths.")
    print(f"Checked {len(paths)} paths in Git HEAD.")


if __name__ == "__main__":
    main()
