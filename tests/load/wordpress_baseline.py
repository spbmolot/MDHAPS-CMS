"""Extract only aggregate counts from up to three private WordPress owner reports."""

import argparse
import csv
import json
import sys
from pathlib import Path

FIELDS = (
    "pilot",
    "phase",
    "posts",
    "pages",
    "image_references",
    "link_references",
    "redirect_rows",
    "batches",
    "conflicts",
    "skipped",
    "missing_sources",
    "unavailable_images",
    "links_without_target",
    "redirect_cycles",
    "redirect_chains",
    "redirects_without_target",
)


def snapshot(report):
    """Whitelist output; never serialize imported identifiers, text, hosts, URLs or timestamps."""
    job = report["job"]
    phase = job["phase"]
    if (phase, job["status"]) not in {
        ("inventory", "ready"),
        ("apply", "completed"),
        ("recheck", "ready"),
    }:
        raise ValueError("Expected a finished inventory, import or comparison")
    groups = report["by_kind"]
    counts = {key: groups.get(key, {}) for key in ("post", "page", "image", "link")}
    redirects = report["redirects"]
    batches = report["batches"]
    if not isinstance(batches, list) or not all(
        isinstance(row, dict)
        and all(isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in row.values())
        for row in [*counts.values(), redirects]
    ):
        raise ValueError("Malformed totals")

    def content(state):
        return counts["post"].get(state, 0) + counts["page"].get(state, 0)

    return {
        "phase": phase,
        "posts": sum(counts["post"].values()),
        "pages": sum(counts["page"].values()),
        "image_references": sum(counts["image"].values()),
        "link_references": sum(counts["link"].values()),
        "redirect_rows": sum(redirects.values()),
        "batches": len(batches),
        "conflicts": content("conflict"),
        "skipped": content("skipped"),
        "missing_sources": content("missing"),
        "unavailable_images": counts["image"].get("unavailable", 0),
        "links_without_target": counts["link"].get("not_found", 0),
        "redirect_cycles": redirects.get("cycle", 0),
        "redirect_chains": redirects.get("chain", 0),
        "redirects_without_target": redirects.get("not_found", 0),
    }


def write_pilots(reports, output):
    rows = []
    for i, report in enumerate(reports, start=1):
        data = snapshot(report) if report is not None else {"phase": "pending"}
        rows.append({"pilot": f"pilot-{i}", **data})
    writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for i in range(1, 4):
        parser.add_argument(f"--pilot-{i}", type=Path, metavar="SUMMARY.json")
    args = parser.parse_args()
    files = [getattr(args, f"pilot_{i}") for i in range(1, 4)]
    try:
        write_pilots(
            [json.loads(path.read_text(encoding="utf-8-sig")) if path else None for path in files],
            sys.stdout,
        )
    except (ValueError, TypeError, KeyError, OSError, AttributeError) as exc:
        parser.error(f"Invalid or incomplete owner report ({type(exc).__name__})")


if __name__ == "__main__":
    main()
