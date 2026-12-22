"""Export the initial schema-025 fixture or a trusted earlier Git release.

The first release has no public predecessor. Migration 026 only adds an
index, so the current application also works with 025. Once a release with
an older schema exists, pass --from-ref <trusted-tag-or-commit> to both
this exporter and recovery_drill.py to exercise that actual release.
"""

import argparse
import subprocess
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX_MIGRATION = "core/api/alembic/versions/20261222_0955_editor_page_order.py"


def export_previous(destination: Path, ref: str | None = None) -> str:
    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", (ref or "HEAD") + "^{commit}"],
        cwd=ROOT, text=True,
    ).strip()
    # Never modify the checkout, reuse an existing export or remove files
    # from an explicitly selected release.
    destination.mkdir(mode=0o700)
    with tempfile.TemporaryFile() as archive:
        subprocess.run(["git", "archive", "--format=tar", commit], cwd=ROOT,
                       stdout=archive, check=True)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as stream:
            members = stream.getmembers()
            if ref is None:
                if INDEX_MIGRATION not in stream.getnames():
                    raise ValueError("Schema 026 is missing. Select a trusted release with --from-ref.")
                members = [item for item in members if item.name != INDEX_MIGRATION]
            stream.extractall(destination, members=members, filter="data")
    label = "release" if ref else "schema 025 fixture"
    print(f"Exported {label} from {commit}", flush=True)
    return commit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="A new directory under a temporary workspace")
    parser.add_argument("--from-ref", help="Trusted earlier Git tag or commit")
    options = parser.parse_args()
    export_previous(options.destination, options.from_ref)
