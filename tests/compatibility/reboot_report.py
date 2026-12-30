"""Check boot receipts from installation_probe.py without publishing machine or content IDs.

Run on a trusted workstation after collecting the two steps on each disposable
host. A valid file documents observations. It cannot authenticate their source.
"""

import argparse
import json
import re
from pathlib import Path

from installation_probe import (
    OPTIONAL_SERVICES,
    REQUIRED_SERVICES,
    check_step,
    origin_url,
    require,
    version_number,
)


def report(receipt, version):
    """Only report the first two steps, even if a later upgrade drill followed."""
    target = receipt["target"]
    require(target["theme"] in ("default", "studio"), "Unknown theme")
    origin_url(target["origin"])
    first, second = receipt["history"][:2]
    publications = receipt["records"]
    require(len(publications) == 2, "Expected one publication and lead per boot")
    for field in ("slug", "post", "form", "lead"):
        values = [record[field] for record in publications]
        require(all(isinstance(v, str) and v.strip() for v in values), "Missing record ID")
        require(values[0] != values[1], "Expected distinct publication and lead receipts")
    state = {"records": [], "history": [], "target": target}
    for i, (step, entry) in enumerate((("installed", first), ("rebooted", second))):
        require(entry["step"] == step and entry["version"] == version, "Unexpected step or version")
        require(entry["os"] in ("Linux", "Windows"), "Expected Linux or Windows")
        require(
            all(re.fullmatch("[0-9a-f]{64}", entry[key]) for key in ("host", "boot")),
            "Invalid machine or boot ID",
        )
        services = set(entry["services"])
        require(
            REQUIRED_SERVICES <= services <= REQUIRED_SERVICES | OPTIONAL_SERVICES,
            "Missing or unexpected service",
        )
        check_step(state, step, target, entry, version)
        state["history"].append(entry)
        state["records"].append(publications[i])
    return {
        "os": first["os"],
        "theme": target["theme"],
        "version": version,
        "os_reboot_verified": True,
        "automatic_services": sorted(first["services"]),
        "publications": 2,
        "leads": 2,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("receipts", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        version_number(args.version)
        reports = [
            report(json.loads(path.read_text(encoding="utf-8-sig")), args.version)
            for path in args.receipts
        ]
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, IndexError) as error:
        # Never log contents or paths from a private receipt.
        parser.error(str(error) if isinstance(error, RuntimeError) else "Invalid boot receipt")
    complete = {entry["os"] for entry in reports} == {"Linux", "Windows"}
    print(json.dumps({"both_systems_observed": complete, "reports": reports}, indent=2))
    return int(not complete)


if __name__ == "__main__":
    raise SystemExit(main())
