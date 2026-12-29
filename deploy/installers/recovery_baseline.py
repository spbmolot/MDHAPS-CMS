"""Export the previous public release for the SQLite and PostgreSQL upgrade drills."""

import argparse
import subprocess
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE_TAG = "v1.0.0"
BASELINE_COMMIT = "897ad7260f2cb0e9c2b4ad2de908ff0bca6b86e7"

TRUSTED = {
    BASELINE_TAG: BASELINE_COMMIT,
    "v1.2.0": "dd298d47e7e887cf079cc2544bd10b0f1bcb7a95",
    "v1.3.1": "d4ac574da5aedd4939dc4fb185088d900138f990",
    "v1.3.0": "d18cb9aea7c57649c348fe96f2c76e4d0e7fa130",
}


def export_previous(destination: Path, ref: str | None = None) -> str:
    selected = ref or BASELINE_TAG
    source = f"refs/tags/{selected}" if selected in TRUSTED else selected
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", "--end-of-options", source + "^{commit}"],
        cwd=ROOT, text=True, stdout=subprocess.PIPE,
    )
    if result.returncode:
        raise ValueError(f"Fetch {source} before the drill or select a trusted release with --from-ref.")
    commit = result.stdout.strip()
    if selected in TRUSTED and commit != TRUSTED[selected]:
        raise ValueError(f"{selected} does not point to the trusted release commit.")
    # Export the complete release so all migrations retain their predecessors.
    destination.mkdir(mode=0o700)
    with tempfile.TemporaryFile() as archive:
        subprocess.run(["git", "archive", "--format=tar", commit], cwd=ROOT,
                       stdout=archive, check=True)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as stream:
            stream.extractall(destination, filter="data")
    print(f"Exported {source} from {commit}", flush=True)
    return commit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="A new directory under a temporary workspace")
    parser.add_argument("--from-ref", help=f"Trusted earlier Git tag or commit (default: {BASELINE_TAG})")
    options = parser.parse_args()
    export_previous(options.destination, options.from_ref)
